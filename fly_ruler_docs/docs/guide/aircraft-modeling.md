# 飞机模型实践

FlyRuler 飞机模型是独立 Python package：配置和资源定义数值合同，Block 表达物理部件，顶层 System 只负责连接、载荷求和和公共接口。开始实现前先确定参考模型、目标保真度、坐标/单位、SO3 表示、公开 `x/xd/u/p/y` 布局、外部数据和可接受的时域误差；不要先写公式再猜这些边界。

## 最小仓库

工作区建模 skill 提供当前 API 对齐的最小模板：

```bash
python .codex/skills/flyruler-aircraft-modeling/scripts/scaffold_model.py \
  --name trainer --destination models/fr_trainer
cd models/fr_trainer
just setup
just pre-commit
```

模板只包含一阶推进、`ConstantGravity`、`RigidBody6DOFQuaternion`、完整路径初值、直接仿真示例和局部测试。它是可运行骨架，不是通用飞机物理；逐步替换示例 Block，并在每层保持编译和测试可用。

## 物理边界

推荐按所有权拆分，而不是按公式数量拆分：

| 部分 | 负责 | 不负责 |
| --- | --- | --- |
| Mass | 质量、对称正定惯量及逆矩阵、质量不确定性 | 刚体积分 |
| Actuator | 命令限幅、速率、位置状态 | 气动力换算 |
| Aero | 大气、相对气流、查表、气动力/力矩 | 刚体状态推进 |
| Engine/Propulsion | 推力、ram drag、发动机力矩 | 重力 |
| Wind subsystem | `WindShear + SteadyWind + DrydenTurbulence` | 随机采样策略 |
| Sensor | truth 到 `clean_y/y` 的测量变换 | 改变 plant truth |
| EOM | `RigidBody6DOFQuaternion` 或 `RigidBody6DOFMatrix` | 重力、气动、推进 |

顶层 System 显式完成 BODY 力/矩求和。重力 Block 输出 NED 重力，需通过 `DCM.T @ gravity_ned` 转到 FRD；气动使用 `vel_body - wind_uvw` 和 `omega_body - wind_omega`。Dryden 输出是气流扰动，不应直接接到力或力矩端口。

只有在层级本身有意义时使用 subsystem，例如由三个 std Block 组成的 wind。不要为每个公式建立 Block，也不要引入 fanout、proxy、sum Block 或只调用一次的薄 helper 来隐藏直线信号流。

## 配置与资源

使用 Pydantic 按物理所有权组织配置，并在进入 Signal 图前验证 shape、有限值、正数尺度、上下限、惯量对称正定性和 inverse 一致性。运行时 `.mat` 或外部 checkout 不属于普通模型依赖；将权威表格转换为 package 内资源，通过 `fr.resource.interpolator()` 使用，并以测试固定轴顺序、breakpoint 单位、flatten order、插值策略和系数符号。

大表和大参数默认值由 core payload 机制外置；不要把它们展开成 expression literal。常规测试读取包内 `.npz`，外部参考实现只允许出现在明确的 reference 生成脚本中，且不应被项目 `check` 当作普通源码分析。

## SO3、坐标与路径

公开物理量默认使用 SI、NED 导航系和 FRD 机体系。SO3 state 必须明确选择表示：

```python
quat = fr.state("quat", (4,), manifold="SO3")
rotation_matrix = fr.state("rotation_matrix", (3, 3), manifold="SO3")
```

两者都表示 BODY→NED，切空间导数都是 3 维 BODY angular velocity；quaternion 为 scalar-first，matrix 为 row-major。实际 EOM 对应 `RigidBody6DOFQuaternion` 与 `RigidBody6DOFMatrix`，不存在未限定表示的 `RigidBody6DOF`。

所有初值、参数、trim、linearize 和测试使用完整路径，例如 `Root.eom::quat`、`Root.wind.params::wind_speed` 与 `Root::u`。根输入、根输出以及生成 layout 中的 slice 都是兼容面；改变名称、顺序或维度时必须同步 examples、冻结参考和文档。

## 风、噪声与不确定性

模型不内部抽随机数。用根输入公开标准化样本，例如 `d` 驱动 Dryden、`n` 驱动传感器噪声；调用方的 loop 或 Monte Carlo runner 决定 seed、相关性和采样频率。Sensor 先形成 truth `clean_y`，再应用 bias/scale/noise 得到 `y`，噪声不得反馈到 plant。

模型不确定性使用运行时参数，在拥有该物理量的 Block 内应用，并以零为标称默认值。相对扰动应有明确范围和裁剪语义；质量/惯量、气动系数、推力等不同 uncertainty family 分别测试，避免一次场景同时改变多个原因。

Dryden 依赖 airspeed 时要避免瞬时 `wind → airspeed → Dryden → wind` 环；可使用不含当前 gust 的机体速度模长、上一拍空速或明确的滤波状态。编译器当前按 Block 调度，不按单个 port 调度；若一个早期 state-derived output 驱动下游，而下游又反馈当前 Block，应在 system 层构造该量或拆出真正的预处理边界。

## Examples 与验证

简单、单模型、固定频率 examples 直接编译模型并用 `for` 调用 `discrete_fn()`；Recorder 保存 `x/xd/u/p/y/effect`。只有多频率、async I/O、依赖等待或 realtime 场景才使用 `LoopTask` 与 `run_async_realtime()`。成熟模型通常提供 inspect、simulate、disturbances、trim/linearize 和 backend comparison；stick、PX4、proto 属于复杂实时 examples。

验证按以下阶梯推进：

1. 配置和资源不变量，包括惯量、表格轴和单位转换。
2. 单 Block 编译与局部数值行为。
3. 精确 `n_x/n_xdot/n_xd/n_u/n_p/n_y/n_e`、完整路径和单步物理符号。
4. 短时积分、quaternion norm 或 matrix orthogonality、NED Down 方向和 air-relative quantities。
5. trim/linearize 以及中间气动力、力矩、`clean_y/y` 的冻结参考。
6. NumPy、CasADi、native、JAX 对同一 `.npz` 时域轨迹的回归；JAX 使用 x64。

先运行最窄测试，再按项目 justfile 执行 `just check`、`just test`、`just build` 和 `just pre-commit`。不要声称未运行的 backend 或外部参考已通过。

## 相关页面

- [建模约定](/guide/conventions)
- [系统搭建](/guide/system-building)
- [模型库](/guide/models/)
- [Simulation Loop](/guide/runtime/loop)
- [积分器与流形](/dev/std/integrator)
