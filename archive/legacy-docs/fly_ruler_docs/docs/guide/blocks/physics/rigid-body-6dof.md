# RigidBody6DOFQuaternion 与 RigidBody6DOFMatrix

两个 Block 共用 `RigidBody6DOFConfig`、平动/转动方程与质量接口，仅姿态存储和对应输出不同。未限定姿态表示的旧 Block 名称已删除，不提供 alias。

| Block | SO3 state | representation | 姿态输出 |
| --- | --- | --- | --- |
| `RigidBody6DOFQuaternion` | `quat (4,)` | scalar-first Quaternion | `quat_out`, `DCM` |
| `RigidBody6DOFMatrix` | `rotation_matrix (3,3)` | row-major RotationMatrix | `rotation_matrix_out`, `DCM` |

## 端口

### 输入

| 名称 | 维度 | 单位 | 说明 |
| --- | --- | --- | --- |
| `force_body` | (3,) | $\mathrm{N}$ | 机体系合力 |
| `moment_body` | (3,) | $\mathrm{N} \cdot  \mathrm{m}$ | 机体系合力矩 |
| `mass` | (1,) | $\mathrm{kg}$ | 仅在 `enable_external_mass=True` 时出现 |
| `inertia` | (3,3) | $\mathrm{kg} \cdot  \mathrm{m}^{2}$ | 仅在 `enable_external_mass=True` 时出现 |
| `inertia_inv` | (3,3) | $1 / (\mathrm{kg} \cdot \mathrm{m}^2)$ | 仅在 `enable_external_mass=True` 时出现 |

### 公共输出

| 名称 | 维度 | 单位 | 说明 |
| --- | --- | --- | --- |
| `pos_ned_out` | (3,) | $\mathrm{m}$ | NED 位置 |
| `vel_body_out` | (3,) | $\mathrm{m} / \mathrm{s }$ | 机体系速度 |
| `omega_body_out` | (3,) | $\mathrm{rad} / \mathrm{s}$ | 机体系角速度 |
| `pos_lla` | (3,) | $\mathrm{}^{\circ}$, $\mathrm{m}$ | 仅在 `enable_geodetic_output=True` 时出现；地理坐标 [lat, lon, alt] |
| `velocity_ned` | (3,) | $\mathrm{m} / \mathrm{s }$ | NED 系速度 |
| `euler_angles` | (3,) | $\mathrm{rad}$ | [roll, pitch, yaw] |
| `DCM` | (3,3) | — | Body→NED 方向余弦矩阵 |
| `gamma` | (1,) | $\mathrm{rad}$ | 由 BODY `u,v,w` 计算的纵向速度角 |
| `chi` | (1,) | $\mathrm{rad}$ | 由 BODY `u,v` 计算的横向速度角；不是 NED geographic course |
| `acceleration_body` | (3,) | $\mathrm{m} / \mathrm{s}^2$ | 机体系线加速度 |
| `angular_acceleration_body` | (3,) | $\mathrm{rad} / \mathrm{s}^{2}$ | 机体系角加速度 |

### 表示特有输出

| Block | 名称 | 维度 | 说明 |
| --- | --- | --- | --- |
| `RigidBody6DOFQuaternion` | `quat_out` | (4,) | scalar-first BODY→NED quaternion |
| `RigidBody6DOFMatrix` | `rotation_matrix_out` | (3,3) | row-major BODY→NED rotation matrix |

两个 Block 都导出 `DCM (3,3)`。Quaternion 版本由 `quat` 计算 `DCM`，Matrix 版本的 `DCM` 就是 `rotation_matrix` 状态。

## 状态

`RigidBody6DOFQuaternion`：

| 名称         | 类型                     | 维度 | 单位                        |
| ------------ | ------------------------ | ---- | --------------------------- |
| `pos_ned`    | $\mathrm{Continuous}$    | (3,) | $\mathrm{m}$                |
| `vel_body`   | $\mathrm{Continuous}$    | (3,) | $\mathrm{m} / \mathrm{s }$  |
| `quat`       | Continuous, manifold=SO3 | (4,) | —                           |
| `omega_body` | $\mathrm{Continuous}$    | (3,) | $\mathrm{rad} / \mathrm{s}$ |

`RigidBody6DOFMatrix`：

| 名称 | 类型 | 维度 | 单位 |
| --- | --- | --- | --- |
| `pos_ned` | Continuous | (3,) | $\mathrm{m}$ |
| `vel_body` | Continuous | (3,) | $\mathrm{m}/\mathrm{s}$ |
| `rotation_matrix` | Continuous, manifold=SO3 | (3,3) | — |
| `omega_body` | Continuous | (3,) | $\mathrm{rad}/\mathrm{s}$ |

## 参数

当 `enable_external_mass=False` 时：

| 名称 | 维度 | 默认值 | 单位 | 说明 |
| --- | --- | --- | --- | --- |
| `mass` | (1,) | `config.mass` | $\mathrm{kg}$ | 质量 |
| `inertia` | (3,3) | `config.inertia` | $\mathrm{kg} \cdot  \mathrm{m}^{2}$ | 惯量矩阵 |
| `inertia_inv` | (3,3) | `config.inertia_inv` | $1 / (\mathrm{kg} \cdot \mathrm{m}^2)$ | 惯量逆矩阵 |
| `ref_lla` | (3,) | `config.ref_lla` | $\mathrm{}^{\circ}$, $\mathrm{m}$ | 仅在 `enable_geodetic_output=True` 时声明；参考原点 LLA |

当 `enable_external_mass=True` 时，`mass`、`inertia`、`inertia_inv` 不声明为参数，而是作为输入端口由外部 Block 提供。

## Config

| 字段 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| `enable_external_mass` | bool | False | 质量/惯量是否由外部输入 |
| `enable_geodetic_output` | bool | True | 是否声明 `ref_lla` 参数和 `pos_lla` 输出 |
| `ref_lla` | list[float] | `[0.0, 0.0, 0.0]` | 参考原点 [lat, lon, alt] |
| `mass` | float | `1.0` | 质量默认值 (kg) |
| `inertia` | list[list[float]] | 3×3 单位矩阵 | 惯量矩阵默认值 (kg·m²) |
| `inertia_inv` | list[list[float]] | 3×3 单位矩阵 | 惯量逆矩阵默认值 (1/(kg·m²)) |

## 数学模型

**平动：**

$$\dot{p}_{\text{ned}} = R_{bn} \cdot v_{\text{body}}$$

$$\dot{v}_{\text{body}} = \frac{F_{\text{body}}}{m} - \omega_{\text{body}} \times v_{\text{body}}$$

**姿态：**

两种姿态状态都是 `SO3` 状态。Block 返回的姿态“导数”都是 3 维切空间角速度，而不是 storage derivative：

$$v_{SO3} = \omega_{\text{body}}$$

Quaternion 版本用右乘更新：

$$q_{next} = q \otimes \exp(\Delta\theta)$$

Matrix 版本直接使用 BODY→NED `rotation_matrix` 状态并采用相同的右乘切空间约定：

$$R_{next}=R\operatorname{Exp}([\Delta\theta]_\times)$$

**转动：**

$$\dot{\omega}_{\text{body}} = I^{-1}(M_{\text{body}} - \omega_{\text{body}} \times (I \cdot \omega_{\text{body}}))$$

**派生输出：** `pos_lla` 由 `ned_position_to_geodetic()` 计算；Quaternion 版本用 `Quaternion` 生成 `euler_angles` 与 `DCM`，Matrix 版本用 `RotationMatrix` 生成 `euler_angles` 并直接输出矩阵状态作为 `DCM`；`gamma`、`chi` 由 `body_vel_to_flight_path(vel_body)` 生成。后两者是 BODY 速度派生量，在存在姿态时不能当作地理 NED 航迹/航向。

## 使用注意事项

- Block **不包含**重力项——需要外部 `ConstantGravity` / `WGS84Gravity` 输出后在外部与气动力合并。
- Block **不包含**气动、推进或地球自转项。
- `enable_external_mass=True` 时质量和惯量可在运行时变化，适合燃油消耗或构型切换。
- `quat` 与 `rotation_matrix` 都是 SO3 storage；Block 不返回 4 维 `q_dot` 或 9 维 `R_dot`，而是返回 3 维 `omega_body`。
- Quaternion identity 是 `[1,0,0,0]`；Matrix identity 是 `np.eye(3)`。不能依赖 `model.x.build({})` 为 SO3 storage 自动生成 identity。
- Matrix 版本的初值必须是合法或接近合法的右手正交矩阵；projected 积分器不为零矩阵或退化列提供静默 fallback。
- `mass`、`inertia`、`inertia_inv` 已声明安全默认值（`1.0 kg`、单位惯量），`model.p.default()` 可用于结构检查和快速原型。`enable_geodetic_output=True` 时 `ref_lla` 默认是零原点。真实模型应显式覆盖这些物理量。

## 示例

```python
import numpy as np
from fly_ruler_std.blocks.physics import RigidBody6DOFConfig, RigidBody6DOFQuaternion

body = RigidBody6DOFQuaternion(
    RigidBody6DOFConfig(enable_external_mass=False),
    name="airframe",
)

p = model.p.build(
    {
        "Root.eom::mass": [10000.0],
        "Root.eom::inertia": np.diag([5000, 20000, 20000]),
        "Root.eom::inertia_inv": np.linalg.inv(np.diag([5000, 20000, 20000])),
        "Root.eom::ref_lla": [30.0, 120.0, 0.0],
    }
)
```

矩阵版本必须以合法或接近合法的 SO3 矩阵初始化：

```python
import numpy as np

x = model.x.build({"Root.eom::rotation_matrix": np.eye(3)})
```

std 仓库提供完整可运行示例，包含 Matrix Block 的系统连接、identity 初始化、100 步积分、正交误差与 determinant 检查：

```bash
cd packages/fly_ruler_std
just example-rotation-matrix
```

## 相关页面

- [ConstantGravity](/guide/blocks/physics/constant-gravity)
- [WGS84Gravity](/guide/blocks/physics/wgs84-gravity)
- [SteadyWind](/guide/blocks/wind/steady-wind)
- [coordinates](/guide/libs/coordinates)
- [rotation](/guide/libs/rotation)
- [Modeling Conventions](/guide/conventions)
