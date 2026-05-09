# coordinates

坐标系变换、气动角计算和大地坐标换算。

## 可用函数

| 对象/函数                           | 用途                                    |
| ----------------------------------- | --------------------------------------- |
| `Frame`                             | 坐标系枚举 (NED, BODY, STABILITY, WIND) |
| `TransformState`                    | 变换上下文（四元数、迎角、侧滑角）      |
| `CoordinateTransformer.transform()` | 通用矢量坐标变换                        |
| `body_vel_to_aero()`                | 机体系速度 → 真空速、迎角、侧滑角       |
| `aero_to_body_vel()`                | 真空速、迎角、侧滑角 → 机体系速度       |
| `body_vel_to_flight_path()`         | 机体系速度 → 航迹角、航向角             |
| `ned_position_to_geodetic()`        | NED → LLA                               |
| `geodetic_to_ned_position()`        | LLA → NED                               |

## 坐标系关系

| 变换             | 说明                       |
| ---------------- | -------------------------- |
| BODY → NED       | 由 `q_bn` 给出             |
| BODY → STABILITY | 绕 Y 轴旋转 `-α`（迎角）   |
| STABILITY → WIND | 绕 Z 轴旋转 `-β`（侧滑角） |

`CoordinateTransformer` 的策略是将任意源坐标系先归一化到 BODY，再变换到目标坐标系。

## `TransformState`

| 字段        | 含义                        |
| ----------- | --------------------------- |
| `q_bn`      | Body→NED 四元数（标量在前） |
| `alpha_rad` | 迎角 (rad)                  |
| `beta_rad`  | 侧滑角 (rad)                |

## `body_vel_to_aero(backend, uvw)`

输入机体系速度 `[u, v, w]`，返回：

| 输出    | 含义   |
| ------- | ------ |
| `V_tas` | 真空速 |
| `alpha` | 迎角   |
| `beta`  | 侧滑角 |

## `ned_position_to_geodetic()` / `geodetic_to_ned_position()`

WGS84 局部切平面近似。不是完整的地球导航解算器。

## 使用条件

- 涉及 STABILITY 或 WIND 坐标系的变换需要提供 `alpha_rad` / `beta_rad`
- NED↔LLA 换算基于局部近似，不宜用于全球导航

## 示例

```python
from fly_ruler_std.libs.coordinates import (
    Frame, TransformState, CoordinateTransformer,
    body_vel_to_aero, ned_position_to_geodetic,
)

# 计算迎角、侧滑角
V_tas, alpha, beta = body_vel_to_aero(backend, uvw)

# 矢量坐标变换
xf = CoordinateTransformer(backend)
vel_ned = xf.transform(uvw, Frame.BODY, Frame.NED,
                       TransformState(q_bn=quat))
```

## 相关页面

- [rotation](/guide/libs/rotation)
- [RigidBody6DOF](/guide/blocks/physics/rigid-body-6dof)
- [SteadyWind](/guide/blocks/wind/steady-wind)
