# 装配与语义边界

`models/fr_quad/src/fr_quad/system.py` 是唯一的装配点：它创建八个块、完成语义接线与合力组装，再把需要对外可见的量提升为根输出。这一章讲清这一层的实现与不能打破的约定。

## 八个块与接线

`QuadSystem.build("Root", cfg)` 创建顶层 IR，并实例化八个块：`MassProperties`、`RigidBody6DOFQuaternion`、`QuadRotorMotor`、`QuadRotorAerodynamics`、`ConstantGravity`、`ExternalWind`、`GroundContact`、`QuadSensor`。刚体用 std 的六自由度块，参数打开 `enable_external_mass=True`、关掉大地坐标输出；重力用 `ConstantGravity`，质量由 `mass.mass` 喂入；地面接触直接用 std 的多点接触块，模型包只提供四点滑橇的默认配置。

合力与力矩也在这一层拼装：

- 合力：`aero.force_body + ground.force_body`，再加上姿态旋转后的重力 `rb.DCM.T @ gravity.g_ned`，写回 `rb.force_body`。
- 力矩：只含气动与地面两项。
- 比力：`specific_force_body` 取气动力与地面力之和除以质量，排除重力、包含地面支撑力。

系统把 21 个信号用 `fr.export` 提升为根输出，包括位置、速度、姿态、转速、气动与地面力/力矩、四个接触力分量、接触点计数，以及 19 维的 `clean_y` 与 `y`。

## 关键数据结构

| 结构 | 位置 | 说明 |
| --- | --- | --- |
| `QuadRotorConfig` | `models/fr_quad/src/fr_quad/config.py` | 标称机体、动力与环境配置的聚合，默认值即实测标定表 |
| `UncertaintyConfig` | `models/fr_quad/src/fr_quad/config.py` | 运行时相对扰动的统一上界 `relative_limit` |
| `SensorNoiseConfig` | `models/fr_quad/src/fr_quad/config.py` | 19 通道逐段 1σ 缩放系数 |
| 参数端口 | 块声明 | `Root.mass::mass_unc`、`Root.aero::thrust_unc` 等，运行时可变、免重编译 |
| 根输出 | `system.py` 的 `fr.export` | 按完整路径访问的 21 个信号 |

## 语义边界

- **单位与坐标系显式声明**：世界 NED、机体 FRD、机体 z 向下、推力沿机体 -z；除含 RPM 或 PWM 的键，配置一律用 SI。
- **四元数是 SO3 状态**：scalar-first 的 `[w, x, y, z]` 表示机体相对 NED，编译产物按 SO3 流形积分，`so3_integrator` 可换。
- **旋翼顺序固定**：`0` 右前、`1` 左后、`2` 左前、`3` 右后，它同时决定力矩力臂与偏航反扭矩符号，改动要带数值回归。
- **刚体与地面方程来自 std**：模型包只做装配、参数与布局，不复制六自由度方程与接触算法。
- **标定表是标称值**：`initial_rpm` 是标称近似悬停转速；接触开启且间隙为零时，非零初始转速会额外产生升力，属于非平衡初值。
- **气动是简化模型**：不建模旋翼入流、桨叶挥舞、地面效应与旋翼陀螺惯量，标定表外插只在饱和裁剪范围内有意义。

## 改这一层的连带影响

改动装配会影响所有下游：块名与 `fr.export` 的名字决定完整路径，`model.x.keys` 与 `y_keys` 随之变化，线性化的 `x_keys`、示例脚本里的路径字典、记录列名都要同步。合力组装的公式若变，比力定义、地面静态预载与配平点都会移动，需要重跑 `just example-trim` 与跨后端回归。

## 怎么验证

- `just test-one tests/test_quad.py`：编译布局与维度、初值默认值、自由落体一步。
- `just test-one tests/test_extended_model.py`：地面静态预载与摩擦、不确定度、外部风、传感器噪声、跨后端一致。
- `just example-inspect`：打印产物与完整路径清单，确认新增导出进入 `y.keys`。

## 相关页面

- [块方程与参数化](/dev/components/quad/02-blocks-config)：四个块文件与配置校验
- [验证与扩展](/dev/components/quad/03-verification)：命令与扩展点
- [core 运行期与产物](/dev/components/core/05-runtime-artifacts)：平坦向量与变量视图
