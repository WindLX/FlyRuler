# 排障

四旋翼模型的多数问题都能归到三类：坐标与符号约定、配置与标定表、跨后端的数值差异。下面按现象排列，先给出可能原因，再给出自查顺序。

## 现象与原因

| 现象 | 先查什么 |
| --- | --- |
| 姿态或推力方向与预期相反 | 约定是世界 NED、机体 FRD、机体 z 向下、推力沿机体 -z，四元数为 scalar-first 的 `[w, x, y, z]` |
| 旋翼力矩方向不对 | 旋翼顺序固定为右前、左后、左前、右后，`motor_directions` 给出反扭矩符号 |
| 静止时下沉或穿地 | `altitude_agl_m` 是接触点到地面的间隙；接触开启且间隙为零时，重心位于静态弹簧预压后的位置 |
| 电机指令没有响应 | 指令是长度 4 的 `[-1, 1]` 数组，先仿射到 PWM 1000 到 2000 再裁剪，确认给的是 `Root::motor_cmds` |
| 后端之间数值不同 | 先统一初值、输入与 `dt`；JAX 默认使用 float32，严格参考需要 float64 时再显式启用 x64；CasADi 的写保护策略也会影响产物复用 |
| 电机部分配平不收敛 | 从 `rpm_to_thrust_table` 反查初始转速，确认 `Root.rotor::motor_rpms` 的导数约束与初值在同一量级 |
| 记录读不回 | `Loader` 必须拿到编译同一个模型的实例，否则列名无法还原成完整路径 |
| 标称初值缓慢漂移 | 默认转速不保证与命令、电机稳态或整机悬停平衡一致；先核对电机目标转速，再检查全部刚体加速度 |
| 加噪后的测量与真值差得离谱 | `Root::sensor_noise` 是标准化样本，通道顺序为 NED 位置、NED 速度、FRD 欧拉角、FRD 陀螺、FRD 比力、四个转速 |
| 不确定度参数没起作用 | 参数端口写错会落在未知键上，用 `model.p.keys` 核对路径 |

## 先做这三件事

1. 打印路径与长度：`model.x.keys`、`model.u.keys`、`model.y.keys` 确认名字，`model.n_x`、`model.n_u`、`model.n_y` 确认维度。
2. 做无动力对照：初始 `motor_rpm=0.0`、指令四路 `-1`、零风与零噪声，调用 `continuous_fn` 核对自由落体或地面支撑；零指令不是停机。
3. 跑最窄的示例：`just example-simulate`（推进与记录）、`just example-free-fall`（地面与触地）、`just example-disturbances`（指令与风的响应方向）。

## 需要更多信息时

提问或排查记录里带上这些内容，能直接定位到层：

- 用的后端与积分器，以及 `ModelSettings` 的 `dt`。
- 复现用的配置来源：`QuadRotorConfig()` 默认值，还是某份 `config.toml`。
- 完整的变量路径与维度（`model.x.keys`、`model.n_x` 等）。
- 复现步骤与期望值、实际值，最好是一步调用（`continuous_fn` 或 `discrete_fn`）的输入输出。
- 跑过的命令与结果：`just test-one tests/test_rotor.py`、`just example-trim` 这类最窄入口的通过情况。

## 相关页面

- [组装与配置](/guide/components/quad/01-build)：块组成、配置来源与编译期选择
- [初值、输入与参数](/guide/components/quad/02-state-input)：初值语义、根输入与参数路径
- [地面、风与扰动](/guide/components/quad/04-scenarios)：接触配置与不确定度
- [quad 实现](/dev/components/quad)：分层、校验与验证入口
