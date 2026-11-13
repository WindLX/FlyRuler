# 物理与数学

六自由度刚体、地面接触与风模型放在 `fly_ruler_std.blocks`，坐标变换、大气与单位工具放在 `fly_ruler_std.libs`。对应示例：`packages/fly_ruler/examples/std/rotation_matrix_6dof.py`（六自由度刚体、地面接触、大气与单位）与 `packages/fly_ruler/examples/std/wind.py`（风切变、稳定风与 Dryden 湍流）。

这一组能力把飞行动力学里最容易写错的约定固定下来：姿态存储为 BODY→NED 的行优先旋转矩阵，机体系用 FRD，导航系用 NED；角度、风速、高度一律 SI。std 只提供约定与方程，不推断也不修正你的坐标系。

独立专题可运行 `packages/fly_ruler/examples/std/physics.py`（刚体）、`packages/fly_ruler/examples/std/rotation.py`（姿态转换）和 `packages/fly_ruler/examples/std/atmosphere.py`（大气模型），单位与有效输入域由各脚本说明。

## 六自由度刚体

<<< @/../packages/fly_ruler/examples/std/rotation_matrix_6dof.py#04-physics-1

`RigidBody6DOFMatrix` 用旋转矩阵表示姿态（`RigidBody6DOFQuaternion` 是对应的四元数版本）；`enable_geodetic_output` 决定是否额外输出地理坐标。刚体的状态在 `Root.body::rotation_matrix`、`Root.body::pos_ned`、`Root.body::omega_body` 这些路径上，输入是机体力与力矩。

工程函数可以直接写进系统里——它们接收并返回信号，切换后端不用改代码：

<<< @/../packages/fly_ruler/examples/std/rotation_matrix_6dof.py#04-physics-2

`body_vel_to_aero(body_velocity)` 一次给出真空速、攻角与侧滑角，`atmos76(altitude[0])` 给出标准大气结果（取 `.density` 等字段），`body_to_ned(quat, body_velocity)` 与 `Quaternion.to_matrix(quat)` 负责坐标与姿态换算。

值得记住的是推进后姿态仍然正交：

<<< @/../packages/fly_ruler/examples/std/rotation_matrix_6dof.py#04-physics-3

刚体的姿态状态走 SO(3) 通道，`so3_integrator` 决定投影方式（示例用 `"rkmk"`），所以长时间推进不会积累正交性误差。

## 地面接触

`GroundContactPoint(cfg, friction_velocity_scale, enabled)` 是一个单点接触块：法向力由穿透量与闭合速度经刚度、阻尼算出并截断到 `max_normal_force`，摩擦力按水平速度分解为纵向滚动阻力与侧向摩擦。它的输出包括 `force_body`、`moment_body`、`penetration`、`normal_force`、`longitudinal_force`、`lateral_force` 与 `contact`。

多接触点的系统用 `GroundContact(cfg)`：`GroundContactConfig` 里给出 `ground_down`、`friction_velocity_scale` 与一组 `contacts`（名称必须互不重复，`enabled=False` 时法向力与接触计数恒为 0）。落地初始位姿可以用 `solve_static_ground_pose(...)` 反解。

## 风与大气

<<< @/../packages/fly_ruler/examples/std/wind.py#04-physics-1

<<< @/../packages/fly_ruler/examples/std/wind.py#04-physics-2

三个风模型按信号连接组合：`WindShear` 由高度给出切变因子，`SteadyWind` 把风向、风速与切变因子合成稳定风，`DrydenTurbulence` 用白噪声输入生成机体系阵风速度与角速度。`DCM` 一律是 BODY-FRD 到 NED 的旋转矩阵，风向以弧度表示。

Dryden 湍流的尺寸参数（`wind_speed_low`、`scale_length_high`、`wing_span`）既可以在配置里写死，也可以用 `expose_*` 打开成可调参数，运行期用 `model.p.build(...)` 覆盖——按飞行阶段换一套湍流参数时用后者。示例里白噪声输入全零，用于确定性演示。

## 工程函数一览

| 能力 | 入口 |
| --- | --- |
| 标准大气 | `libs.atmosphere.atmos76(altitude)` → `AtmResult`（`density` 等） |
| 姿态旋转 | `libs.rotation.Quaternion`、`libs.rotation.RotationMatrix` |
| 坐标与空速 | `libs.coordinates.body_to_ned`、`body_vel_to_aero`（还有 aero/NED/地理之间的转换函数） |
| 单位换算 | `libs.units.Length`、`Speed`、`Mass`、`Force`、`Moment`、`Inertia`、`Pressure`、`Temperature`、`Angle` |

接收并返回 `Signal` 的函数是表达式函数，直接写进块里；接收数组的是设计阶段用的数值工具。全部坐标与导航转换函数的可运行清单见 `packages/fly_ruler/examples/std/coordinates.py`。

## 单位换算：标量、序列与信号共用入口

读取一组英制高度或温度时，可以直接传列表或元组，不必先构造数组：

<<< @/../packages/fly_ruler/examples/std/units.py#sequences

`altitude_m` 是 `[0.0, 304.8, 3048.0]`，`temperature_k` 是形状为 `(2, 2)` 的开尔文数组。`Length.ft_to_m(1000)` 则返回 Python `float`，可直接用于模型配置字段。

- **普通数值 Sequence**：列表、元组、`range` 和规则嵌套序列统一返回 `float64` NumPy 数组，保留嵌套形状；空序列也可换算。不尝试重建原容器类型。
- **已有数值数组**：继续使用 NumPy、JAX 或 CasADi 原生算术，不转成宿主 NumPy 数组；形状和后端不变，dtype 按原生规则提升，不承诺整数输入仍是整数。不修改输入数组。
- **Signal**：在 Block 中直接调用同一个换算方法，结果仍是 Signal，可参与编译与求导。含 Signal 的列表先显式构造成 `fr.math.vector(...)` 或 `fr.math.matrix(...)`。

普通序列中不接受字符串、复数、符号值或混合后端对象，遇到这些元素抛出 `TypeError`；不规则嵌套序列抛出 `ValueError`。传入原生数组时，元素运算的支持范围和错误由相应后端决定。

温度方法转换的是**绝对温度**：`Temperature.celsius_to_kelvin(0)` 返回 `273.15`。温差没有这个偏移，不能调用绝对温度换算方法。单位方法只转换数值，不为数值附加量纲标签，也不会检查调用方是否把英尺误当作米。

## 边界与常见坑

| 现象 | 先查什么 |
| --- | --- |
| 姿态越推越歪 | 用了 `"euler"` 之类的普通积分器；SO(3) 状态要配 `so3_integrator`（示例用 `"rkmk"`） |
| 坐标含义搞混 | 姿态是 BODY→NED 的行优先矩阵，机体系 FRD、导航系 NED；方向符号错了结果会整体反号 |
| 速度方向不对 | `body_to_ned` 的输入是四元数加机体速度，注意传入的是哪一组量 |
| 没有地面力 | 接触块的 `enabled` 为 `False`，或 `ground_down` 与初始高度不匹配（穿透量为正则力才出现） |
| 湍流没有输出 | 白噪声输入全零；需要随机湍流时把噪声接进 `noise` 端口 |
| 单位数量级离谱 | 高度用 m、速度用 m/s、角度用 rad；换算走 `libs.units`，不要在块里手写常数 |

## 这一章用到的 API

- [标准块：物理](/api/std/blocks/physics/index)：`RigidBody6DOFMatrix`、`RigidBody6DOFQuaternion`、`ConstantGravity`、`WGS84Gravity`、`GroundContact`
- [标准块：风](/api/std/blocks/wind/index)：`SteadyWind`、`WindShear`、`DrydenTurbulence`
- [库：大气](/api/std/libs/atmosphere)：`atmos76`
- [库：旋转](/api/std/libs/rotation)与[库：坐标](/api/std/libs/coordinates)：姿态与坐标换算
- [库：单位](/api/std/libs/units)：量纲换算
- [编译与后端](/guide/components/core/03-compile)：`so3_integrator` 与后端选择
