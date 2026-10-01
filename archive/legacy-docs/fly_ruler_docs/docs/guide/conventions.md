# 建模约定

FlyRuler 的标准飞行动力学约定是 SI 单位、NED 导航系和 FRD（Forward-Right-Down）机体系。下面的规则描述当前 `fly_ruler_std`、`RigidBody6DOFQuaternion` 与飞机模型实际使用的语义；个别 Block 的端口文档可以声明明确例外。

## 坐标、位置与速度

| 名称 | 分量 | 正方向 | 常用量 |
| --- | --- | --- | --- |
| NED | `[north, east, down]` | 北、东、地心方向 | `pos_ned`、`vel_ned`、`gravity_ned` |
| BODY / FRD | `[forward, right, down]` | 机头、右翼、机腹 | `vel_body=[u,v,w]`、`force_body`、`moment_body`、`omega_body=[p,q,r]` |
| LLA | `[latitude_deg, longitude_deg, altitude_m]` | 纬度、经度、椭球高 | `ref_lla`、`pos_lla` |

因此 NED 的 `down` 为正，而 LLA 的 `altitude` 为上为正：`altitude_m = ref_altitude_m - pos_ned[2]`。重力在 NED 中通常是 `[0, 0, +m g]`；转换到 BODY 后再与其他 BODY 力相加。

`fly_ruler_std.libs.coordinates` 当前不实现 `STABILITY` / `WIND` Frame 枚举或通用 Frame transformer。气动角由 `body_vel_to_aero()` 直接从 FRD 速度计算；需要自定义稳定轴、风轴或传感器轴时，模型应显式使用 Signal 公式或 quaternion rotation，而不是依赖不存在的抽象。

## 姿态与 DCM

标准姿态状态可以是 scalar-first unit quaternion `[w, x, y, z]`，也可以是 row-major `3×3` rotation matrix；两者都表示 **BODY → NED**：

$$v_{ned}=R_{bn}(q)v_{body},\qquad v_{body}=R_{bn}(q)^Tv_{ned}$$

`Quaternion.rotate_vector(q, v)` 将 `v` 按 `q` 的方向旋转；所以 NED→BODY 必须传 `Quaternion.conjugate(q)`。`euler_to_quat()` / `quat_to_euler()` 使用 roll-pitch-yaw `[phi, theta, psi]` 的 Z-Y-X（3-2-1）序列，单位为 rad。正 `w`、正 `down` 与正 BODY z 都指向下方；正 pitch 在该 BODY→NED 定义下使机头向上、BODY x 在 NED 的 down 分量变负。

SO3 状态的连续导数始终是 BODY 角速度 `[p, q, r]` 的 3 维切空间量，不是 4 维 `q_dot` 或 9 维矩阵导数。默认 RKMK 或可选 projected 积分策略由 `CompilerSpec.so3_integrator` 决定，详见 [积分器与流形](/dev/std/integrator)。

```python
import fly_ruler_core as fr
import numpy as np

quat = fr.state("quat", (4,), manifold="SO3")
rotation_matrix = fr.state("rotation_matrix", (3, 3), manifold="SO3")
fr.dynamics({quat: omega_body, rotation_matrix: omega_body})
```

Quaternion identity 是 `[1,0,0,0]`，rotation-matrix identity 是 `np.eye(3)`。`(9,)` 不属于受支持的矩阵表示，矩阵扁平接口统一为 row-major。当前 fr_quad、fr_gtm、fr_f16 与 fr_evtol 继续使用 Quaternion representation，因此它们的 `::quat` 路径、向量布局与冻结参考数据不因双表示支持而改变。

模型外部不直接传播任意 quaternion/matrix 数组。Proto 与 PX4 Python API 统一使用 `fly_ruler_proto_python.Attitude`：构造入口接受 scalar-first quaternion、row-major rotation matrix 或 RPY，内部建立合法单位 SO(3) 不变量，wire 始终编码为 quaternion。Euler 是派生视图，不属于 `DerivedState`，管理 API 通过 `attitude.roll/pitch/yaw` 按需提供。

## 气动量与角度

对 `vel_body=[u,v,w]`：

$$V=\sqrt{u^2+v^2+w^2},\qquad\alpha=\operatorname{atan2}(w,u),\qquad\beta=\operatorname{atan2}(v,\sqrt{u^2+w^2})$$

正 `alpha` 对应正 BODY `w`，正 `beta` 对应正 BODY `v`。`aero_to_body_vel(V, alpha, beta)` 是上述定义的逆。`body_vel_to_flight_path()` 返回 `atan2(-w, sqrt(u²+v²))` 和 `atan2(v,u)`；后者只是由 **BODY 速度**得到的横向角，不是带姿态变换的地理 NED course。需要真实航迹/航向时，应先计算 `vel_ned` 再按 NED 分量定义。

## 单位与端口命名

默认单位是 m、s、rad、kg、N、N·m、kg·m²。`SteadyWind.wind_direction` 与 `DrydenTurbulence.wind_direction` 都使用 rad；LLA 的 latitude/longitude 仍使用 deg，LLA altitude 使用 m。

| 命名 | 语义 |
| --- | --- |
| `pos_ned` / `vel_ned` | NED 位置或速度 |
| `vel_body` / `force_body` / `moment_body` | FRD/BODY 量 |
| `omega_body` | BODY 角速度 `[p, q, r]` |
| `quat` | scalar-first BODY→NED quaternion |
| `rotation_matrix` / `DCM` | row-major BODY→NED rotation matrix |
| `*_lla` | `[latitude_deg, longitude_deg, altitude_m]` |

## Recorder 列名

Recorder 固定保留 `batch`、`step`、`time`，并将变量按 `x:`、`xd:`、`u:`、`p:`、`y:`、`effect:` 前缀写入列。标量列名为 `prefix:path`，向量为 `prefix:path[i]`，矩阵为 `prefix:path[i,j]`。模型与工具脚本应传完整路径，避免同名变量的解析歧义。

相关页面：[coordinates](/guide/libs/coordinates)、[rotation](/guide/libs/rotation)、[RigidBody6DOFQuaternion](/guide/blocks/physics/rigid-body-6dof)、[Recorder](/guide/runtime/recorder)。
