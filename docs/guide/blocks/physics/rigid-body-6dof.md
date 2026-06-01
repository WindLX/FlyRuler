# RigidBody6DOF

飞行器刚体六自由度动力学——标准库中最核心的飞行动力学 Block。

## 端口

### 输入

| 名称          | 维度  | 单位                                   | 说明                                    |
| ------------- | ----- | -------------------------------------- | --------------------------------------- |
| `force_body`  | (3,)  | $\mathrm{N}$                           | 机体系合力                              |
| `moment_body` | (3,)  | $\mathrm{N} \cdot  \mathrm{m}$         | 机体系合力矩                            |
| `mass`        | (1,)  | $\mathrm{kg}$                          | 仅在 `enable_external_mass=True` 时出现 |
| `inertia`     | (3,3) | $\mathrm{kg} \cdot  \mathrm{m}^{2}$    | 仅在 `enable_external_mass=True` 时出现 |
| `inertia_inv` | (3,3) | $1 / (\mathrm{kg} \cdot \mathrm{m}^2)$ | 仅在 `enable_external_mass=True` 时出现 |

### 输出

| 名称                        | 维度  | 单位                              | 说明                     |
| --------------------------- | ----- | --------------------------------- | ------------------------ |
| `pos_ned_out`               | (3,)  | $\mathrm{m}$                      | NED 位置                 |
| `vel_body_out`              | (3,)  | $\mathrm{m} / \mathrm{s }$        | 机体系速度               |
| `quat_out`                  | (4,)  | —                                 | 姿态四元数（标量在前）   |
| `omega_body_out`            | (3,)  | $\mathrm{rad} / \mathrm{s}$       | 机体系角速度             |
| `pos_lla`                   | (3,)  | $\mathrm{}^{\circ}$, $\mathrm{m}$ | 地理坐标 [lat, lon, alt] |
| `velocity_ned`              | (3,)  | $\mathrm{m} / \mathrm{s }$        | NED 系速度               |
| `euler_angles`              | (3,)  | $\mathrm{rad}$                    | [roll, pitch, yaw]       |
| `DCM`                       | (3,3) | —                                 | Body→NED 方向余弦矩阵    |
| `gamma`                     | (1,)  | $\mathrm{rad}$                    | 航迹角                   |
| `chi`                       | (1,)  | $\mathrm{rad}$                    | 航向角                   |
| `acceleration_body`         | (3,)  | $\mathrm{m} / \mathrm{s}^2$       | 机体系线加速度           |
| `angular_acceleration_body` | (3,)  | $\mathrm{rad} / \mathrm{s}^{2}$   | 机体系角加速度           |

## 状态

| 名称         | 类型                            | 维度 | 单位                        |
| ------------ | ------------------------------- | ---- | --------------------------- |
| `pos_ned`    | $\mathrm{Continuous}$           | (3,) | $\mathrm{m}$                |
| `vel_body`   | $\mathrm{Continuous}$           | (3,) | $\mathrm{m} / \mathrm{s }$  |
| `quat`       | Continuous, manifold=SO3        | (4,) | —                           |
| `omega_body` | $\mathrm{Continuous}$           | (3,) | $\mathrm{rad} / \mathrm{s}$ |

## 参数

当 `enable_external_mass=False` 时：

| 名称          | 维度  | 默认值                     | 单位                                   | 说明         |
| ------------- | ----- | -------------------------- | -------------------------------------- | ------------ |
| `mass`        | (1,)  | `config.mass`              | $\mathrm{kg}$                          | 质量         |
| `inertia`     | (3,3) | `config.inertia`           | $\mathrm{kg} \cdot  \mathrm{m}^{2}$    | 惯量矩阵     |
| `inertia_inv` | (3,3) | `config.inertia_inv`       | $1 / (\mathrm{kg} \cdot \mathrm{m}^2)$ | 惯量逆矩阵   |
| `ref_lla`     | (3,)  | `config.ref_lla`           | $\mathrm{}^{\circ}$, $\mathrm{m}$      | 参考原点 LLA |

当 `enable_external_mass=True` 时，`mass`、`inertia`、`inertia_inv` 不声明为参数，而是作为输入端口由外部 Block 提供。

## Config

| 字段                   | 类型            | 默认值              | 说明                           |
| ---------------------- | --------------- | ------------------- | ------------------------------ |
| `enable_external_mass` | bool            | False               | 质量/惯量是否由外部输入        |
| `ref_lla`              | list[float]     | `[0.0, 0.0, 0.0]`  | 参考原点 [lat, lon, alt]       |
| `mass`                 | list[float]     | `[1.0]`            | 质量默认值 (kg)                |
| `inertia`              | list[list[float]] | 3×3 单位矩阵      | 惯量矩阵默认值 (kg·m²)         |
| `inertia_inv`          | list[list[float]] | 3×3 单位矩阵      | 惯量逆矩阵默认值 (1/(kg·m²))   |

## 数学模型

**平动：**

$$\dot{p}_{\text{ned}} = T_{b2n}(q) \cdot v_{\text{body}}$$

$$\dot{v}_{\text{body}} = \frac{F_{\text{body}}}{m} - \omega_{\text{body}} \times v_{\text{body}}$$

**姿态：**

姿态状态 `quat` 是 `SO3` 状态，底层以 unit quaternion 存储。Block 返回的姿态“导数”是切空间角速度：

$$v_{SO3} = \omega_{\text{body}}$$

积分器用右乘更新：

$$q_{next} = q \otimes \exp(\Delta\theta)$$

**转动：**

$$\dot{\omega}_{\text{body}} = I^{-1}(M_{\text{body}} - \omega_{\text{body}} \times (I \cdot \omega_{\text{body}}))$$

**派生输出：** `pos_lla` 由 `ned_position_to_geodetic()` 计算；`euler_angles`、`DCM` 由四元数工具生成；`gamma_rad`、`chi_rad` 由 `body_vel_to_flight_path()` 生成。

## 使用注意事项

- Block **不包含**重力项——需要外部 `ConstantGravity` / `WGS84Gravity` 输出后在外部与气动力合并
- Block **不包含**气动、推进或地球自转项
- `enable_external_mass=True` 时质量和惯量可在运行时变化，适合燃油消耗或构型切换
- `quat` 是 SO3 流形状态的 unit-quaternion 存储表示；Block 不返回 4 维 `q_dot`，而是返回 3 维 `omega_body`
- `mass`、`inertia`、`inertia_inv`、`ref_lla` 已声明安全默认值（`1.0 kg`、单位惯量、零原点），`model.p.build({})` 即可用于结构检查和快速原型。真实模型应显式覆盖

## 示例

```python
from fly_ruler_std.blocks.physics import RigidBody6DOF

body = system.add_block(
    RigidBody6DOF,
    name="airframe",
    config=RigidBody6DOF.Config(enable_external_mass=False),
)

# 设置参数
p = model.p.build({
    "mass": 10000.0,
    "inertia": np.diag([5000, 20000, 20000]),
    "inertia_inv": np.linalg.inv(np.diag([5000, 20000, 20000])),
    "ref_lla": [30.0, 120.0, 0.0],
})
```

## 相关页面

- [ConstantGravity](/guide/blocks/physics/constant-gravity)
- [WGS84Gravity](/guide/blocks/physics/wgs84-gravity)
- [SteadyWind](/guide/blocks/wind/steady-wind)
- [coordinates](/guide/libs/coordinates)
- [rotation](/guide/libs/rotation)
- [Modeling Conventions](/guide/conventions)
