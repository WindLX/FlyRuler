# RigidBody6DOF

## Purpose

实现飞行器刚体六自由度动力学，是 FlyRuler 标准库中最核心的飞行动力学 Block。

## Description

`RigidBody6DOF` 维护位置、机体系速度、姿态四元数和机体系角速度四类连续状态，并从力与力矩输入计算平动与转动导数。输出端除原始状态外，还包含 `LLA` 位置、`NED` 速度、Euler 角、`DCM`、航迹角、航向角以及当前推导得到的线/角加速度。

## Ports

### Inputs

| 名称 | 维度 | 单位 | 说明 |
| --- | --- | --- | --- |
| `force_body` | `(3,)` | `N` | 机体系合力 |
| `moment_body` | `(3,)` | `N*m` | 机体系合力矩 |
| `mass` | `(1,)` | `kg` | 仅在 `enable_external_mass=True` 时为输入 |
| `inertia` | `(3,3)` | `kg*m^2` | 仅在 `enable_external_mass=True` 时为输入 |
| `inertia_inv` | `(3,3)` | `1/(kg*m^2)` | 仅在 `enable_external_mass=True` 时为输入 |

### Outputs

| 名称 | 维度 | 单位 | 说明 |
| --- | --- | --- | --- |
| `pos_ned` | `(3,)` | `m` | NED 位置 |
| `vel_body` | `(3,)` | `m/s` | 机体系速度 |
| `quat` | `(4,)` | `dimensionless` | 姿态四元数 |
| `omega_body` | `(3,)` | `rad/s` | 机体系角速度 |
| `pos_lla` | `(3,)` | `deg,m` | 地理位置 |
| `velocity_ned` | `(3,)` | `m/s` | NED 速度 |
| `euler_angles` | `(3,)` | `rad` | `[roll, pitch, yaw]` |
| `DCM` | `(3,3)` | `dimensionless` | Body 到 NED 方向余弦矩阵 |
| `gamma_rad` | `(1,)` | `rad` | 航迹角 |
| `chi_rad` | `(1,)` | `rad` | 航向角 |
| `acceleration_body` | `(3,)` | `m/s^2` | 机体系线加速度 |
| `angular_acceleration_body` | `(3,)` | `rad/s^2` | 机体系角加速度 |

## States

| 名称 | 类型 | 维度 | 单位 | 说明 |
| --- | --- | --- | --- | --- |
| `pos_ned` | Continuous | `(3,)` | `m` | NED 位置 |
| `vel_body` | Continuous | `(3,)` | `m/s` | 机体系速度 |
| `quat` | Continuous | `(4,)` | `dimensionless` | 标量在前四元数，manifold=`Quaternion` |
| `omega_body` | Continuous | `(3,)` | `rad/s` | 机体系角速度 |

## Parameters

当 `enable_external_mass=False` 时，以下对象为参数：

| 名称 | 维度 | 单位 | 说明 |
| --- | --- | --- | --- |
| `mass` | `(1,)` | `kg` | 质量 |
| `inertia` | `(3,3)` | `kg*m^2` | 惯量矩阵 |
| `inertia_inv` | `(3,3)` | `1/(kg*m^2)` | 惯量逆矩阵 |
| `ref_lla` | `(3,)` | `deg,m` | 参考原点 LLA |
| `init_pos_ned` | `(3,)` | `m` | 初始 NED 位置 |
| `init_vel_body` | `(3,)` | `m/s` | 初始机体系速度 |
| `init_euler_angles` | `(3,)` | `rad` | 初始 Euler 角 |
| `init_omega_body` | `(3,)` | `rad/s` | 初始角速度 |

## Configuration

| 字段 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| `enable_external_mass` | `bool` | `False` | 质量与惯量是否改由上游输入 |

## Mathematical Model / Governing Equations

平动方程：

```text
pos_dot_ned = T_body_to_ned(quat) * vel_body
vel_dot_body = force_body / mass - omega_body × vel_body
```

姿态方程：

```text
quat_dot = 0.5 * quat * [0, p, q, r]
```

转动方程：

```text
omega_dot_body = inertia_inv * (moment_body - omega_body × (inertia * omega_body))
```

派生输出：

- `pos_lla` 由 `ned_position_to_geodetic()` 计算
- `euler_angles` 与 `DCM` 由 `Quaternion` 工具生成
- `gamma_rad`、`chi_rad` 由 `body_vel_to_flight_path()` 生成
- `acceleration_body` 与 `angular_acceleration_body` 直接取自本步导数

## Units and Frames

- 状态与输入输出同时跨越 `BODY`、`NED` 和 `LLA` 三类语义。
- `force_body`、`moment_body`、`vel_body`、`omega_body` 均在 `BODY`。
- `pos_ned`、`velocity_ned`、`g_ned` 等导航量在 `NED`。
- `pos_lla` 采用 `[lat_deg, lon_deg, alt_m]`。

## Behavior Notes

- Block 本身不包含重力、气动、推进或地球自转项，必须由外部模型将相应力和力矩合成后输入。
- `enable_external_mass=True` 时，质量和惯量可在运行时变化，适合燃油消耗或构型切换建模。
- 四元数归一化并未在本 Block 内显式执行，数值稳定性依赖积分器与整体建模策略。

## Typical Use

- 固定翼、旋翼或导弹 6-DOF 主模型
- 控制律闭环、导航与扰动耦合仿真
- 生成 `Recorder` 可直接消费的姿态、航迹与加速度通道

## Example

```python
body = system.add_block(
    RigidBody6DOF,
    name="airframe",
    config=RigidBody6DOF.Config(enable_external_mass=False),
)
```

## See Also

- [Physics](/std/blocks/physics)
- [coordinates](/std/libs/coordinates)
- [rotation](/std/libs/rotation)
- [ConstantGravity](/std/blocks/constant-gravity)
