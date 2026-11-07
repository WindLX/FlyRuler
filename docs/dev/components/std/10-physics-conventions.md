# 物理、坐标与数值约定

本章把 std 物理块和工程函数中的坐标、单位、形状及分段数值行为放在一起，帮助组合模型时沿用源码已经实现的约定。

## 阅读顺序

| 顺序 | 源码（相对 `packages/fly_ruler`） | 重点 |
| --- | --- | --- |
| 1 | `python/fly_ruler_std/libs/rotation.py` | 四元数分量顺序、RPY 顺序、BODY 到 NED 的旋转操作 |
| 2 | `python/fly_ruler_std/libs/coordinates.py` | FRD 机体速度、NED 导航速度、气动角和 LLA 的关系 |
| 3 | `python/fly_ruler_std/blocks/physics/rigid_body_6dof.py` | 两种 SO(3) 状态表示、刚体方程和端口单位 |
| 4 | `python/fly_ruler_std/blocks/physics/gravity.py`、`blocks/physics/ground_contact.py` | NED 重力方向、接触点力的变换和分段边界 |
| 5 | `python/fly_ruler_std/blocks/wind/steady.py`、`blocks/wind/dryden.py` | 风向输入约定、体轴转换、滤波器状态与内英制换算 |
| 6 | `python/fly_ruler_std/libs/atmosphere.py`、`libs/units.py` | 大气高度裁剪和单位显式转换 |

## BODY FRD、NED 与姿态

标准刚体把机体轴定义为 FRD：前、右、下；导航位置及导航速度用 NED：北、东、下。源码中的 `DCM` 将 BODY-FRD 分量旋转到 NED，因此 `velocity_ned = DCM @ vel_body`，反向把 NED 向量送入机体轴时使用转置 `DCM.T @ vector_ned`。`RigidBody6DOFQuaternion` 状态 `quat:(4,)` 按 `[w,x,y,z]` 存储；`RigidBody6DOFMatrix` 的 `rotation_matrix:(3,3)` 是同一个 BODY→NED 姿态。两者都把姿态标为 core 的 `SO3` 流形状态，而不是任意四维或九维欧氏状态。

`Quaternion.from_euler` / `to_euler` 使用 `[phi, theta, psi]`、弧度和 `Rz(psi) Ry(theta) Rx(phi)` 主动旋转约定；`Quaternion.derivative` 对机体系角速度按 `q_dot = 0.5 q ⊗ [0, omega_body]` 构造切向量。刚体声明的 SO(3) 动力学把角速度传给姿态状态，实际积分的流形保持策略由 core 的 SO(3) 积分器处理。欧拉角在俯仰 ±π/2 附近表示不唯一，避免把其作为连续优化状态；四元数和矩阵在数学上同属姿态，但存储维度、约束及输出名称不同。

刚体平动/转动方程直接见 `rigid_body_6dof.py`：`acc = force_body / mass - cross(omega_body, vel_body)`，`domega = inertia_inv @ (moment_body - cross(omega_body, inertia @ omega_body))`；位置导数取旋转到 NED 的速度。这里重力可由 `ConstantGravity` 或 `WGS84Gravity` 给出 NED 力 `[0,0,m g]`，其正 Down 分量符合 NED 轴向，合力连接前须把重力旋到机体轴或在同一 NED 力接口组合，不能将 FRD 和 NED 三元组直接相加。

两种刚体的 `gamma`、`chi` 都以 NED 地速为依据、输出 rad：先求 `v_ned = DCM @ v_body`，再计算 $\gamma=\operatorname{atan2}(-V_D,\sqrt{V_N^2+V_E^2+\epsilon^2})$、$\chi=\operatorname{atan2}(V_E,V_N)$，其中 $\epsilon=10^{-3}$ m/s。航迹角向上爬升为正，航向从北向东为正；水平速度正则化使静止时 gamma 的导数有限，静止时 chi 没有物理方向，也不保证该点导数。这些量不是机体系速度给出的气流角，姿态变化必须参与转换。

## 接触、风、大气与单位

`GroundContactPoint` 中接触点相对质心的位置 `point_body` 是 FRD 米制向量，位置 `position` 是质心 NED 米制向量，`point_ned = position + DCM @ point_body`。当地面 Down 坐标为 `ground_down` 时，仅当接触点 Down 坐标大于地面值才有正穿透；闭合速度取 NED Down 速度的正部，法向力由刚度乘穿透加阻尼乘闭合速度，再裁剪到 `[0,max_normal_force]`。法向力向量在 NED 中指向负 Down，之后通过 `DCM.T` 转回机体；力矩为 `cross(point_body, force_body)`。摩擦用水平投影和带 `friction_velocity_scale` 的速度范数平滑分母，纵向滚阻与侧向摩擦的符号都反抗对应速度。

`SteadyWind` 的输入风向以 rad 表示，其 NED 水平矢量由源码的负号构造，再乘切变系数并用 `DCM.T` 转为机体系。不要仅凭变量名将它解释成“风吹向”或“风来自”的某种角定义，连接时要遵从该块源码所实现的符号约定。`WindShear` 将输入米换算为英尺并将参考高度裁剪到 `[1,1000] ft`；`DrydenTurbulence` 也在内部转换为英制来构造滤波器和查表，公开输入/输出仍使用 m、m/s、rad/s。Dryden 包含连续滤波器状态和白噪声输入，非零阵风依赖噪声及运行状态，不能把整个风模型视为纯函数。

`atmos76` 接收 Signal 高度（m），计算等效高度后把高度裁剪在 0 至 11000 m，再求温度、压力、密度和声速。因此边界外导数受 clip 分段影响。坐标与旋转函数也以 Signal 运算构造表达式，可参与模型后端计算。相反，`solve_static_ground_pose` 接受 NumPy 数值配置并返回 NumPy 位姿；`libs/linear_system` 是数组数值工具。`units.py` 是显式换算常量/函数的特殊模块，输入输出类型可为普通标量、数值 Sequence、数组或 Signal，并不构成带单位检查的量纲类型系统。

| 接口类别 | 例子 | 语义 |
| --- | --- | --- |
| Signal 表达式 | `Quaternion.to_matrix`、`body_vel_to_aero`、`atmos76` | 用 core 数学操作建模，可在块声明中组合 |
| 有状态 Signal Block | `RigidBody6DOFQuaternion`、`DrydenTurbulence`、`GroundContact` | 有模型状态、输入或配置，随编译模型运行 |
| 普通数组工具 | `solve_static_ground_pose`、`libs/linear_system` | 在模型外对数值数组进行计算，不参与 Signal 方程 |
| 通用单位换算 | `Length.m_to_ft`、`Speed.mps_to_fps` | 显式比例换算；实际承载类型跟随输入运算 |

角度接口在姿态和风向函数中使用 rad；地理 `ref_lla`/`pos_lla` 明确是 `[lat(deg), lon(deg), alt(m)]`。长度、速度、质量、力和力矩按 m、m/s、kg、N、N·m；惯量为 kg·m²。`units` 中部分英制换算并非严格精确定义，调用处应以函数名和实现常数为准，不要手工重复转换。

## 形状与可微边界

形状是接口的一部分：四元数 `(4,)`，DCM `(3,3)`，位置/速度/力 `(3,)`，标量常以 `(1,)` Signal 表示；刚体质量是 `(1,)`，惯量是 `(3,3)`。矩阵转向量化用于参数构造时还需留意 CasADi 对矩阵 reshape 的列优先语义。API 的 `dim` 声明应与表达式真实形状相符。

可微性取决于所用函数及工作点，而不是库名：`clip`、`max`、`if_else` 和地面接触的穿透/力上限会在分段边界不光滑；`atan2` 在相关输入同时为零处角度未定义；标准 `body_vel_to_aero` 在零速附近有范数/方向奇异。源码另提供带平滑正则的 `body_vel_to_aero_regularized`，但其前飞假设不适用于反向飞行。`horizontal_velocity_direction` 与接触摩擦使用平滑范数；平滑可改善边界附近导数，不会令所有物理模型全局光滑，也不能替代对输入域的说明。

## 贯穿例子：力和速度走同一坐标路径

```python
# body.DCM 是 BODY-FRD -> NED；body.velocity_ned = body.DCM @ body.vel_body
wind_ned = -wind_speed * fr.math.vector([fr.math.cos(wind_dir), fr.math.sin(wind_dir), 0.0])
wind_body = body.DCM.T @ wind_ned
```

该片段对应 `SteadyWind` 的构造。若进一步求空速，应先用 `velocity_ned` 与 NED 风矢量做差，再用 `DCM.T` 旋回体轴，最后交给 `body_vel_to_aero`；把 NED 风直接从 BODY-FRD 速度中相减会混合坐标系。使用接口时还应区分该块的风向符号约定与外部气象数据所采用的风向定义。

## 修改连带影响与最窄验证

坐标或姿态公式变化会影响刚体输出、重力/风/接触连接、配平结果和下游气动模型；单位或 shape 变化会影响端口连接、参数构建、记录布局与求解变量维数；分段函数或正则化变化会影响 CasADi Jacobian、JAX 编译及优化工作点。应使用固定姿态/坐标向量检查旋转方向、用独立静态平衡或已知解析值检查物理量，并覆盖边界的两侧与恰好边界点。

在 `packages/fly_ruler` 下，地面接触最窄入口是 `just test-python-one tests/std/blocks/test_ground_contact.py`，其他标准块和风信号组合用 `just test-python-one tests/std/blocks/test_signal_blocks.py`；旋转、坐标、大气和单位用 `just test-python-one tests/std/libs`，若只改单类库则运行对应 `tests/std/libs/test_*.py` 文件。运行相关教学源可用 `just test-examples`。

## 相关页面

- [标准块配置生命周期](09-block-lifecycle.md)：结构期、参数期与变量路径。
- [块实现](02-blocks.md)与[扩展 std](05-extending.md)：增加物理块和 Signal 库函数的入口。
- [物理与数学用户手册](/guide/components/std/04-physics)：刚体、接触、风、大气与坐标用法。
- [坐标与状态声明（core 用户手册）](/guide/components/core/01-declare)：Signal、维数和状态的声明基础。
