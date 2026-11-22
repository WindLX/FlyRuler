# 物理与数学

`fly_ruler_std.blocks` 提供了六自由度刚体、地面接触与风场模型，`fly_ruler_std.libs` 提供了坐标变换、标准大气与单位换算工具。这一套能力统一了飞行力学中最容易出错的坐标与单位约定：

- **坐标系**：机体采用前-右-下（FRD），导航采用北-东-地（NED），姿态矩阵为 BODY→NED 的行优先旋转矩阵。
- **单位制**：全库统一使用国际单位制（m、m/s、rad、kg、N、N·m），单位换算工具不自动推断或隐式转换。

对应示例：`rotation_matrix_6dof.py`、`wind.py`、`physics.py`、`rotation.py`、`atmosphere.py`、`coordinates.py`、`units.py`（均位于 `packages/fly_ruler/examples/std/`）。

## 六自由度刚体

<<< @/../packages/fly_ruler/examples/std/rotation_matrix_6dof.py#04-physics-1

`RigidBody6DOFMatrix` 使用旋转矩阵表示姿态（对应的四元数版本为 `RigidBody6DOFQuaternion`），通过 `enable_geodetic_output` 控制是否额外输出地理经纬高。刚体状态位于 `Root.body::rotation_matrix`、`Root.body::pos_ned`、`Root.body::omega_body` 等路径，输入为机体系合力与合力矩。

`fly_ruler_std.libs` 中的表达式函数可直接写入系统或块中，并随声明一起编译到任意后端：

<<< @/../packages/fly_ruler/examples/std/rotation_matrix_6dof.py#04-physics-2

- `body_vel_to_aero(body_velocity)`：返回真空速、迎角与侧滑角。
- `atmos76(altitude[0])`：计算 1976 标准大气参数（`.density`、`.temperature`、`.pressure` 等）。
- `body_to_ned(quat, body_velocity)` 与 `Quaternion.to_matrix(quat)`：执行机体系与导航系之间的向量与姿态转换。

将 `ModelSettings(so3_integrator="rkmk")` 配合 SO(3) 姿态状态使用，可在长时间积分中保持旋转矩阵的正交性：

<<< @/../packages/fly_ruler/examples/std/rotation_matrix_6dof.py#04-physics-3

## 地面接触

- **单点接触（`GroundContactPoint`）**：根据穿透量与闭合速度计算法向力（受 `max_normal_force` 限制），并按水平速度分解纵向滚动阻力与侧向摩擦力，输出 `force_body`、`moment_body`、`penetration` 与接触标志 `contact`。
- **多点接触（`GroundContact`）**：通过 `GroundContactConfig` 集中配置地面高度 `ground_down`、摩擦速度尺度与一组命名接触点；落地初始静止位姿可通过 `solve_static_ground_pose(...)` 反解。

## 风场与大气

<<< @/../packages/fly_ruler/examples/std/wind.py#04-physics-1

<<< @/../packages/fly_ruler/examples/std/wind.py#04-physics-2

风切变（`WindShear`）、稳定风（`SteadyWind`）与 Dryden 湍流（`DrydenTurbulence`）通过信号串联组合，其中 `DCM` 为 BODY-FRD 到 NED 的旋转矩阵、风向单位为弧度。Dryden 湍流的尺度参数既可在配置中固定，也可通过 `expose_*` 暴露为运行期可调参数。

## 工程函数与单位换算

| 能力 | 常用入口 |
| --- | --- |
| 标准大气 | `libs.atmosphere.atmos76(altitude)` |
| 姿态旋转 | `libs.rotation.Quaternion`、`libs.rotation.RotationMatrix` |
| 坐标与空速 | `libs.coordinates.body_to_ned`、`body_vel_to_aero`（详见 `examples/std/coordinates.py`） |
| 单位换算 | `libs.units.Length`、`Speed`、`Mass`、`Force`、`Moment`、`Inertia`、`Pressure`、`Temperature`、`Angle` |

单位换算函数同时支持 Python 标量、列表/元组、NumPy/CasADi/JAX 原生数组以及建模期的 `Signal` 信号：

<<< @/../packages/fly_ruler/examples/std/units.py#sequences

::: tip 绝对温度与温差

`Temperature.celsius_to_kelvin` 等温度换算针对**绝对温度**（例如 $0^\circ\text{C} \to 273.15\text{ K}$）；计算温度差值请直接按比例换算，避免叠加零点偏移。

:::

## 常见报错排查

| 现象 | 排查方向 |
| --- | --- |
| 姿态矩阵随时间失去正交性 | 确认 `ModelSettings` 中启用了 SO(3) 积分器（如 `so3_integrator="rkmk"`） |
| 速度或力方向整体反号 | 核对姿态定义为 BODY→NED 行优先矩阵，机体系为 FRD、导航系为 NED |
| 地面接触力始终为零 | 检查 `enabled` 开关，以及 `ground_down` 与初始高度是否产生正穿透量 |
| Dryden 湍流输出为零 | 确认是否向 `noise` 端口接入非零白噪声信号 |
| 物理量数量级异常 | 确认全模型统一使用 SI 单位（m、m/s、rad），借助 `libs.units` 显式换算 |

## 下一步

- [标准块：物理](/api/std/blocks/physics/) 与 [标准块：风](/api/std/blocks/wind/)
- [库函数 API](/api/std/libs/atmosphere)：大气、旋转、坐标与单位接口
- [求配平点与线性化](/guide/analysis/trim-linearize)：在建立完整飞行器动力学后求解工作点
