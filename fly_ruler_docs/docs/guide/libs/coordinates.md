# coordinates

`fly_ruler_std.libs.coordinates` 是一组只构造 core `Signal` 表达式的轻量函数。它不提供 `Frame` 枚举、`TransformState`、`CoordinateTransformer`，也不接受 backend 参数；在 `@fr.block` 或 `@fr.system` 内调用，由编译后端决定数组实现。

## 公开函数

| 函数 | 输入 | 输出 / 语义 |
| --- | --- | --- |
| `body_vel_to_aero(uvw)` | BODY/FRD `[u,v,w]` | `(tas, alpha, beta)` |
| `body_vel_to_aero_regularized(uvw, speed_epsilon=...)` | 前向飞行 BODY/FRD 速度 | 零速附近具有有限导数的 `(tas, alpha, beta)` |
| `horizontal_velocity_direction(velocity_ned, speed_epsilon=...)` | NED 速度 | 连续水平二维方向向量，零速时趋近零 |
| `aero_to_body_vel(tas, alpha, beta)` | 真空速与气动角 | BODY/FRD `[u,v,w]` |
| `body_vel_to_flight_path(uvw)` | BODY/FRD `[u,v,w]` | `(gamma, chi_body)`，不含姿态变换 |
| `body_to_ned(q, v_body)` | BODY→NED quaternion、BODY 向量 | NED 向量 |
| `ned_to_body(q, v_ned)` | BODY→NED quaternion、NED 向量 | BODY 向量 |
| `ned_position_to_geodetic(pos_ned, ref_lla)` | NED 位移、LLA 原点 | 局部近似 LLA |
| `geodetic_to_ned_position(lla, ref_lla)` | LLA、LLA 原点 | 局部近似 NED 位移 |

## 速度与气动角

```python
from fly_ruler_std.libs.coordinates import body_vel_to_aero

tas, alpha, beta = body_vel_to_aero(vel_body)
```

函数严格使用：`alpha = atan2(w, u)`，`beta = atan2(v, sqrt(u²+w²))`。因此这组函数只适用于 FRD `vel_body`，不可把 ENU、FLU 或 NED 速度直接传入。

固定翼模型需要覆盖静止和滑跑状态时使用 `body_vel_to_aero_regularized()`。它使用 `smooth_norm` 计算 TAS，并以正则化的正向速度图计算 alpha/beta；默认 `speed_epsilon=1e-3`，单位与输入速度一致。该函数假设正向飞行，不是倒飞气动角定义。

heading 在零水平速度时没有定义，不能通过 `atan2` 后加 epsilon 修复。梯度算法可使用 `horizontal_velocity_direction()` 返回的二维向量，只有在水平速度明确非零时再转换为 course angle。

`body_vel_to_flight_path()` 的 `gamma = atan2(-w, sqrt(u²+v²))` 与 `chi_body = atan2(v,u)` 都由 BODY 速度求得。在有姿态的飞行器上，`chi_body` 不等于 NED course；要得到地理航迹，先计算 `vel_ned = body_to_ned(quat, vel_body)`，再自行以 NED 分量计算所需角度。

## BODY ↔ NED

这里的 quaternion 是 scalar-first **BODY→NED** 姿态：

```python
from fly_ruler_std.libs.coordinates import body_to_ned, ned_to_body

vel_ned = body_to_ned(quat_body_to_ned, vel_body)
vel_body = ned_to_body(quat_body_to_ned, vel_ned)
```

函数参数在源码中历史性命名为 `q_bn`，但其计算语义与 `RigidBody6DOFQuaternion.quat` 一致：`body_to_ned()` 直接旋转，`ned_to_body()` 先取共轭。不要根据参数名反转 quaternion。

## NED ↔ LLA

`ref_lla` 与返回的 LLA 都是 `[latitude_deg, longitude_deg, altitude_m]`；NED 是 `[north_m, east_m, down_m]`。实现使用 WGS-84 子午圈/卯酉圈曲率半径的一阶局部切平面近似，适合模型原点附近的位置输出，不能替代全球导航、长距离航线或严格 ECEF/ENU 转换。局部 longitude 比例含 `cos(latitude)`，因此参考点不能位于或数值上接近极点；实现不会用 epsilon 隐藏该坐标系失效。

<<< @/snippets/coordinates_minimal.py

相关页面：[建模约定](/guide/conventions)、[rotation](/guide/libs/rotation)、[RigidBody6DOFQuaternion](/guide/blocks/physics/rigid-body-6dof)。
