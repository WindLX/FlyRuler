# FlyRuler 示例

先用 [mainline/first_order.py](mainline/first_order.py) 比较两个增益的响应，再学习混合系统与记录。网站的[快速上手](../../../docs/guide/quickstart.md)提供完整可复制代码，[任务示例索引](../../../docs/examples/index.md)按难度与目标指路；教学页面引用同一源文件。

## 准备

首次学习只需 Python 3.12+ 与 `python -m pip install "fly-ruler>=0.3.0"`；复制脚本后可在任意目录运行。已有仓库并希望修改实现时，运行 `just setup` 建立基础 core/std 环境。三后端对比使用 `just setup jax`；完整开发与工程验证使用 `just setup-dev`。Graph 和 Plot 随同一个 `fly-ruler` 包安装；源码开发分别在 `packages/fly_ruler/graph/`、`packages/fly_ruler/plot/` 执行 `just build` 准备包内网页。JAX 示例按主题说明平台和精度策略：混合主线固定 CPU x64，`std/env.py` 固定 CPU、默认遵循 JAX float32，并保留进程已有的 x64 设置。显式选择尚未安装的后端时会给出安装错误。

## 阅读顺序

| 顺序 | 示例 | 主题 | 运行命令 |
| --- | --- | --- | --- |
| 1 | [mainline/first_order.py](mainline/first_order.py) | NumPy 一阶模型 → 修改增益 → 曲线比较 | `python packages/fly_ruler/examples/mainline/first_order.py --show` |
| 2 | [mainline/hybrid_system.py](mainline/hybrid_system.py) | 声明混合系统 → 编译 → 十步运行 → Parquet 记录与回读 | `uv run --no-sync python packages/fly_ruler/examples/mainline/hybrid_system.py` |
| 3 | 同一主线 | NumPy、CasADi 与 CPU JAX 的相同轨迹和输出时序 | 同上，选择 `--backend all` |
| 4 | [std/workflow.py](std/workflow.py) | 标准状态空间块、大气函数、同步循环和记录回读 | `uv run --no-sync python packages/fly_ruler/examples/std/workflow.py --output results/std_workflow` |

主线默认使用自动清理的临时目录。需要保留模型与数据时，传入 `--output results/hybrid_recording`；目录按后端分开，记录名是 `hybrid_recording`。编译后会打印可直接交给 Graph 的 artifact 路径；Plot 读取对应 `<后端>/recording` 目录。

## 一阶首课的预期结果

`first_order.py` 固定使用 NumPy、Euler 步长 0.1 秒，初态 0、输入 1。默认比较增益 1、2，运行 5 秒后分别为 `0.994846`、`1.989692`；`--gain 1 3` 把第二次实验的增益改为 3，末态为 `2.984539`。`--show` 打开 Plot，`--output DIR` 保存含初态的 51 行 CSV，不要求 JAX 或本地编译器。

## 混合主线的预期结果

设步长为 0.1 秒、输入为 1、增益为 2，连续状态从 1 开始，离散状态从 0 开始。Euler 递推为 `x[k+1] = 0.9*x[k] + 0.2`，离散累加为 `xd[k+1] = xd[k] + 1`；十步后 `x = 1.6513215599`、`xd = 10`。

现行离散执行输出中，`position` 使用新连续状态，`sample_sum` 使用旧离散状态，所以第十个样本的 `sample_sum = 9`。样本 `time` 是示例约定的步末时间；它不能将不同输出分量的时序变成同一个状态时刻。脚本逐点验证这项约定，并按完整路径回读 x、xd、y、p 和时间列。

独立脚本位于 `core/` 与 `std/`，对应的实际用法与类型契约由下列脚本和工程验证提供。

## 独立专题

在根目录运行 `uv run --no-sync python packages/fly_ruler/examples/<下表路径>`。带命令行参数的脚本用 `--help` 查看后端选择和输出位置；纯计算或静态类型专题按模块开头说明直接运行。支持 `--output DIR` 的脚本默认使用临时目录，传入该参数可保留结果。先看普通声明与运行，再按需要进入Signal检查、类型协议或原生构建。

| 阶段 | 示例 | 学到的用法 |
| --- | --- | --- |
| 排障 | [core/error_contracts.py](core/error_contracts.py) | 真实触发连接维度、目标能力与算子提供者错误，并验证修复后的模型 |
| 建模 | [core/dsl.py](core/dsl.py) | 层级声明、连接、约束、effects 和 Jacobian |
| 建模 | [core/authoring.py](core/authoring.py) | 配置关联、公开句柄与Signal元数据、层级接线 |
| 数学 | [core/expressions.py](core/expressions.py) | Signal表达式、向量shape与二维插值组合 |
| 数学 | [core/math_shapes.py](core/math_shapes.py) | 数组构造、形状、索引与更新 |
| 数学 | [core/math_elementwise.py](core/math_elementwise.py) | 有效域、逐元素函数和平滑函数 |
| 数学 | [core/math_logic.py](core/math_logic.py) | 符号比较、逻辑与条件选择 |
| 数学 | [core/math_linear_algebra.py](core/math_linear_algebra.py) | 矩阵运算、归约与线性求解 |
| 资源 | [core/resources.py](core/resources.py) | 一维/二维插值、向量输出及运行包搬迁 |
| 资源 | [core/resources_cubic.py](core/resources_cubic.py) | 非等距二维cubic插值、梯度、Hessian与线性延拓 |
| 矩阵表 | [core/sparse.py](core/sparse.py) | 自动稀疏存储、查询 JVP、非线性调度二阶导数与保存加载 |
| 编译 | [core/compile.py](core/compile.py) | prepare → compile → runtime.bind、三后端、显式缓存与闭合保存恢复 |
| 编译 | [core/casadi_blocks.py](core/casadi_blocks.py) | auto、精确 Block 覆盖、SX/MX 调用与策略报告恢复 |
| 编译 | [core/compilation_resources.py](core/compilation_resources.py) | 声明预算与编译阶段诊断 |
| 时序 | [core/discrete_sampling.py](core/discrete_sampling.py) | 同一模型的步初/步末采样与提交前输出 |
| 运行 | [core/runtime.py](core/runtime.py) | 变量视图、具名返回和 CasADi DM/SX/MX |
| 运行 | [core/flow.py](core/flow.py) | 可变时长物理流、零流恒等与两段推进 |
| 算子 | [core/operators.py](core/operators.py) | 显式注册、自定义 JAX JVP、保存与新进程加载；见[用户章节](../../../docs/guide/components/core/08-operators.md) |
| 扩展 | [core/extensions.py](core/extensions.py)、[core/types_contracts.py](core/types_contracts.py) | 自定义后端及静态类型契约 |
| 原生 | [core/native.py](core/native.py) | `--native` 真实构建单样本与批量扩展 |
| 浮点策略 | [core/subnormal.py](core/subnormal.py) | 默认 inherit、显式 FTZ/DAZ、其他后端探针和普通/晚期快照计时 |
| 导出 | [core/artifacts.py](core/artifacts.py) | 从 ModelProgram 导出 C++/PX4 工程；构建参数和环境见 `--help` |
| 标准块 | [std/continuous.py](std/continuous.py)、[std/discrete.py](std/discrete.py)、[std/discrete_state_space.py](std/discrete_state_space.py)、[std/blocks.py](std/blocks.py) | 连续/离散 SS 与 LPV、x_out、外部调度、离散时序及组装 |
| 物理 | [std/physics.py](std/physics.py)、[std/rotation_matrix_6dof.py](std/rotation_matrix_6dof.py) | 重力、刚体、地面接触、静力姿态与 SO3 |
| 风场 | [std/wind.py](std/wind.py) | 稳定风、风切变和 Dryden 的连接与输入 |
| 工程 | [std/coordinates.py](std/coordinates.py)、[std/rotation.py](std/rotation.py)、[std/units.py](std/units.py)、[std/atmosphere.py](std/atmosphere.py) | 坐标、姿态有效域、单位和标准大气 |
| 控制 | [std/linear_system.py](std/linear_system.py)、[std/linear_design.py](std/linear_design.py)、[std/solvers.py](std/solvers.py) | 线性系统分析/设计/变换、配平和线性化 |
| 运行 | [std/env.py](std/env.py) | 非零状态初值、纯状态环境步进、JAX JIT/vmap 与 CasADi 原生转换 |
| 调度 | [std/loops.py](std/loops.py) | 同步/异步循环、任务阶段和停止条件 |
| 记录 | [std/record.py](std/record.py) | 同步/批量/异步记录及完整路径回读 |
| 拓扑 | [std/graph.py](std/graph.py) | 内存模型、保存产物与只读Graph网页 |
| 绘图 | [std/plot.py](std/plot.py) | 多面板、稳定颜色、阶梯/标记、XY回环、百万点尖峰与浏览器呈现编辑 |
| 配置复用 | [std/plot_record.py](std/plot_record.py) | Record内存与Parquet取数、无模型Loader、Presentation导出重载与真实网页验证 |

core 示例将声明入口 `fly_ruler_core.api` 与编译、产物、工程模块分开：`ModelSettings` 描述数值设置，`CompileOptions` 控制生成，`OperationContext` 选择本次操作的 store 和缓存策略。`artifacts.save` 返回可搬迁的产物路径；`artifacts.read_target` 恢复目标程序，`runtime.bind` 创建执行实例，不重新选择后端。

JAX 示例运行 CPU x64；原生/C++ 构建需要本机 C/C++ 工具链，PX4 实际构建还需要适用的 PX4 checkout。执行工程测试时，这些前提通过显式环境变量选择，默认回归不执行 PX4 SITL 构建。

## 验证

在包目录运行 `just test-examples`，各脚本在独立临时工作目录执行并自动清理产物。查看带参数脚本的选项时使用 `--help`；直接计算专题的输入与预期结果写在模块说明里。

`core/types_contracts.py` 是静态类型契约，随包的示例 strict mypy 检查；它没有仿真主程序。native 示例真实构建可用 `FLYRULER_TEST_NATIVE_EXAMPLES=1`，C++ 工程示例用 `FLYRULER_TEST_CPP_EXAMPLES=1`，PX4 SITL 构建用 `FLYRULER_PX4_ROOT` 显式选择环境。

## 在 Python 中查看拓扑

`uv run python packages/fly_ruler/examples/std/graph.py` 演示无缓存模型的后台网页与 HTTP 读取；加 `--serve` 打开浏览器并阻塞查看，Ctrl+C 后返回。`--save <新目录>` 演示保存后查看，`--artifact <产物路径>` 演示直接查看已有产物而不重新编译。
