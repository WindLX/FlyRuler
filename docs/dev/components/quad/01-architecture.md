# 装配与语义边界

`models/fr_quad/src/fr_quad/system.py` 是唯一的装配点：它创建八个块、完成语义接线与合力组装，只导出控制反馈，把诊断量声明为 effects。初值、输入打包和主机观测读取放在 `init.py`，路径语义放在 `layout.py`，均不参与物理装配。

## 八个块与接线

`QuadSystem.build("Root", cfg)` 声明系统并实例化八个块：`MassProperties`、`RigidBody6DOFQuaternion`、`QuadRotorMotor`、`QuadRotorAerodynamics`、`ConstantGravity`、`ExternalWind`、`GroundContact`、`QuadSensor`。刚体来自 std，打开 `enable_external_mass=True`、关闭大地坐标输出；重力用 `ConstantGravity`，地面接触用 std 的多点接触块，模型包只提供四点滑橇默认布局。

令 $C_{nb}$ 表示 BODY-to-NED 旋转矩阵，$F_a,F_c$ 分别是机体系气动力和接触力。牛顿方程要求刚体合力包含重力，而加速度计比力排除重力，因此装配采用：

$$
F_b=F_a+F_c+C_{nb}^{T}(m g_n),\qquad M_b=M_a+M_c,\qquad f_b=(F_a+F_c)/m.
$$

气流速度取 `rb.vel_body - wind.wind_body`。质量与惯量由质量块提供给刚体，电机转速供气动与传感器使用，刚体姿态同时驱动重力、风与接触块。

根输出只有 `Root::clean_y` 与 `Root::y`，各 19 维；状态从 `model.x` 读取。气动载荷诊断由气动块就地声明为 `Root.aero::force_body`、`Root.aero::moment_body`，装配层声明质量、风和接触 effects，不把同一物理量重复提升为控制输出。

## 关键数据结构

| 结构 | 位置 | 说明 |
| --- | --- | --- |
| `QuadRotorConfig` | `config.py` | 聚合 `mass`、`motor`、`aero`、std `ground`、`sensor_noise`；只负责组合与装载 |
| `MassConfig`、`MotorConfig`、`RotorLoadsConfig`、`SensorNoiseConfig` | `components/` 对应文件 | 局部参数、默认值、校验与方程在同一模块 |
| `QuadPaths` | `layout.py` | 区分物理实例 `root` 与公开输入输出 `io_root`，不缓存向量偏移 |
| 初始化与读取函数 | `init.py` | 主机物理初值、后端原生输入打包、显式主机观测读取 |
| 参数端口 | 块声明 | 质量、惯量、载荷等运行时变化免重编译 |
| 反馈与诊断 | `fr.export` / `fr.effect` | 控制反馈进入 y，诊断进入 effects |

## 语义边界

- **单位与坐标系显式声明**：世界 NED、机体 FRD、机体 z 向下、推力沿机体 -z；除 RPM、PWM 与无量纲字段外，配置用 SI。
- **四元数是 SO3 状态**：scalar-first `[w,x,y,z]` 表示机体相对 NED；独立模型的状态存储为 17 维、导数切空间为 16 维，实际布局以 SDK 为准。
- **旋翼顺序固定**：FR、RL、FL、RR，同时决定滚转/俯仰力臂与偏航符号。
- **物理方程与使用层分离**：系统不分配运行期状态，不读取主机数组，不依赖某个后端；原生输入打包可用于 JAX tracing 与 CasADi 符号表达式，观测转主机是显式操作。
- **初值不是标定配置**：`motor_rpm` 是运行期初态。默认近似悬停值不保证电机或整机平衡；地面平衡使用零转速和标称运行时参数。
- **气动是简化模型**：不建模旋翼入流、桨叶挥舞、地面效应与旋翼陀螺惯量。

## 改这一层的连带影响

改实例名、公开输入输出或诊断名时，同步 `QuadPaths`、示例、记录回读与线性化路径。嵌套实例不能通过显示名猜路径，应显式传 `QuadPaths(root="Root.aircraft", io_root="Root")`。初始化只覆盖本实例状态，保留父系统其他状态的默认值。

改合力公式时，比力、自由落体、接触静态预压与工作点都会变化，需要对应物理判据和轨迹回归。配置变更应修改拥有该参数的局部模块，避免在聚合配置中重新实现校验。

## 怎么验证

- `just test-one tests/test_quad.py`：编译维度、默认初值与自由落体。
- `just test-one tests/test_extended_model.py`：接触、摩擦、不确定度、风与噪声。
- `just test-one tests/test_model_tools.py`：嵌套路径、原生输入、观测、产物恢复、Graph 与记录端点。
- `just example-inspect`：打印完整布局并打开 Graph；自动化使用 `--no-graph`。

## 相关页面

- [块方程与参数化](/dev/components/quad/02-blocks-config)：局部配置与方程
- [验证与扩展](/dev/components/quad/03-verification)：命令与扩展点
- [core 运行期与产物](/dev/components/core/05-runtime-artifacts)：平坦向量与变量视图
