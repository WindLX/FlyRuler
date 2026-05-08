# coordinates

## Purpose

提供坐标系变换、气动角计算与 `NED`/地理坐标换算。

## Available Functions

| 对象/函数 | 用途 |
| --- | --- |
| `Frame` | 坐标系枚举 |
| `TransformState` | 变换上下文 |
| `CoordinateTransformer.transform()` | 通用矢量坐标变换 |
| `body_vel_to_aero()` | 由机体系速度求空速、迎角、侧滑角 |
| `aero_to_body_vel()` | 由空速、迎角、侧滑角恢复机体系速度 |
| `body_vel_to_flight_path()` | 求航迹角与航向角 |
| `down_to_altitude()` | `NED Down` 到高度 |
| `ned_position_to_geodetic()` | `NED` 到 `LLA` |
| `geodetic_to_ned_position()` | `LLA` 到 `NED` |

## Function Reference

### `Frame`

`Frame` 定义四种物理坐标系：

- `NED`
- `BODY`
- `STABILITY`
- `WIND`

### `TransformState`

| 字段 | 含义 |
| --- | --- |
| `q_bn` | Body 到 NED 的四元数 |
| `alpha_rad` | 迎角 |
| `beta_rad` | 侧滑角 |

### `CoordinateTransformer.transform(vector, src, tgt, state)`

将三维矢量从 `src` 坐标系变换到 `tgt` 坐标系。实现策略是 `src -> BODY -> tgt`。

### `body_vel_to_aero(backend, uvw)`

输入机体系速度 `[u, v, w]`，输出：

- `V_tas`
- `alpha`
- `beta`

### `aero_to_body_vel(backend, V_tas, alpha, beta)`

按标准关系恢复：

```text
u = V cos(alpha) cos(beta)
v = V sin(beta)
w = V sin(alpha) cos(beta)
```

### `body_vel_to_flight_path(backend, uvw)`

输出：

- `gamma` 航迹角
- `chi` 航向角

### `ned_position_to_geodetic()` / `geodetic_to_ned_position()`

使用 `WGS84` 局部切平面近似在 `NED` 与地理坐标间互转。

## Frames / Units / Conventions

### NED / BODY / STABILITY / WIND Relationship

| 变换 | 说明 |
| --- | --- |
| `BODY -> NED` | 由 `q_bn` 给出 |
| `BODY -> STABILITY` | 绕 Y 轴旋转 `-alpha` |
| `STABILITY -> WIND` | 绕 Z 轴旋转 `-beta` |

### Quaternion Convention

- 四元数为标量在前 `[q0, q1, q2, q3]`
- `q_bn` 表示 Body 到 NED

### Euler Convention

- 顺序为 `roll, pitch, yaw`
- 旋转序列对应 `Z-Y-X`

### Preconditions

- 若涉及 `STABILITY` 或 `WIND`，必须提供 `alpha_rad` / `beta_rad`
- `NED`/`LLA` 换算基于局部近似，不是完整地球导航解算器

## Usage Examples

```python
V_tas, alpha, beta = body_vel_to_aero(backend, uvw)
vel_ned = CoordinateTransformer(backend).transform(
    uvw,
    Frame.BODY,
    Frame.NED,
    TransformState(q_bn=quat),
)
```

## Related Blocks

- [RigidBody6DOF](/std/blocks/rigid-body-6dof)
- [SteadyWind](/std/blocks/steady-wind)
- [DrydenTurbulence](/std/blocks/dryden-turbulence)
