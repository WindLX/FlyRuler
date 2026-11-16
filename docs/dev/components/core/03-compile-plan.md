# 编译与计划

编译阶段把 IR 变成可执行计划：先静态检查，再物化、布局、调度、切片与雅可比规划，最后产出 `PyCompiledPlan`。诊断按阶段收集；前置阶段失败时会阻止依赖它的后续处理。

## Rust 侧的编译器

`rust/src/compiler.rs` 声明了子模块，逐个对应编译流水线上的一段：

| 模块                 | 职责                                              |
| -------------------- | ------------------------------------------------- |
| `check.rs`           | 静态检查器：在物化之前校验 `SystemIR`             |
| `materialize.rs`     | 把经过检查的 IR 物化成编译器内部表示              |
| `plan.rs`            | 产出 `CompiledPlan`（编译产物）                   |
| `layout.rs`          | 端口到扁平信号向量的布局映射                      |
| `schedule.rs`        | 执行顺序与调度                                    |
| `execution_slice.rs` | 生成系统内核所需的依赖切片                        |
| `jacobian.rs`        | 延迟的系统级 Jacobian 查询编译                    |
| `lower.rs`           | 表达式 lowering：为复杂表达式生成合成的 `Expr` 块 |
| `route.rs`           | 信号路由                                          |
| `diagnostics.rs`     | 结构化诊断                                        |
| `artifact.rs`        | 编译产物 `CompiledPlan` 的数据结构                |

`ffi/compiled.rs` 把编译器入口与产物包成 `PyCompiler` 与 `PyCompiledPlan`；Python 侧只通过这两个对象工作。

## Python 侧的编排

公共入口位于 `fly_ruler_core.compiler`，模型设置位于 `model/settings.py`，生成设置位于 `codegen/options.py`，模型程序位于 `model/program.py`，目标事实与执行契约位于 `artifacts/target.py`：

| 入口 | 说明 |
| --- | --- |
| `ModelSettings` | `dt`、`integrator`、`so3_integrator`，属于模型数值语义 |
| `CompileOptions` | `prune_unused`、`casadi`，属于目标生成决策 |
| `OperationContext` | 可选 `store`、`cache`、`verbosity`、`color`，仅作用于本次操作 |
| `compiler.prepare(declaration, settings=..., context=...)` | 解析积分方法、调用 Rust 检查与规划、完成资源数学准备，形成 `ModelProgram` |
| `compiler.compile(program, target=..., options=..., context=...)` | 消费模型程序，为明确目标生成 `TargetProgram` |
| `runtime.bind(target_or_path)` | 按已保存目标绑定运行依赖，创建 `RuntimeInstance`、CasADi 或 native 实例 |
| `artifacts.save` / `open` / `read_program` / `read_target` | 保存依赖闭包、分层读取描述与恢复模型程序 |
| `projects.export(program_or_target, target=..., output_dir=...)` | 生成 C++ 或 PX4 源码工程，不返回运行实例 |

NumPy、JAX 与自定义 Python 后端共用既有生成协议；CasADi 与 native 继续消费现有函数集。Block 编译规则归 `codegen/casadi/blocks.py`，运行恢复归产物与 runtime 边界，不由 Compiler 对象保存会话。结构诊断格式化为带完整路径的清单。

## 准备阶段的输入与交付

`compiler/_prepare/` 拥有完整准备流程：`_plan.py` 接入 Rust，`_resources.py` 组织资源，`_interpolation.py` 执行后端无关的样条求解。资源种类与即时约束位于 `model/resources/_declarations.py`，规范数学表示位于 `model/resources/_prepared.py`。声明 API 不导入 codegen 或 SciPy；只有实际准备 cubic 资源时才加载样条求解依赖。

`ModelProgram` 交付既有计划、规范描述、已解析的数值设置、`PreparedResources` 与统一只读资产。`plan_key` 表示底层结构计划；`program_key` 还覆盖实际布局、数值设置与准备资源。积分别名在 prepare 时固定为规范名称，未知方法在准备时失败。同一计划的不同 dt 或积分方法具有不同模型程序身份。

准备缓存按计划身份和数学准备版本复用，数值设置不迫使相同资源重复求解；刷新和只读仍遵循操作上下文。准备算法或规范表示变化时提升资源准备版本。完整模型资产不会因某个生成目标的活根裁剪而丢失。

## 计划里有什么

`PyCompiledPlan` 是结构、布局与调度的事实源；模型数值设置与准备资源由 `ModelProgram` 一并拥有。计划包含：

- **变量空间**：状态、状态导数、离散状态、输入、参数、输出与派生量的路径、维度、dtype 与单位；运行时视图 `VariableView` 直接读它。
- **向量布局**：每个变量在扁平向量里的 `start`/`stop` 与切片（`layout.rs`、`VariableInfo`）。
- **执行顺序**：块与表达式的调度顺序，`ModelLayout.execution_order` 会把它暴露给用户。
- **切片计划**：每个执行入口需要读写哪一段向量，并为代码生成确定依赖闭包。
- **雅可比计划**：`fr.jacobian` 声明的查询在编译期落成具体计划（`PyJacobianPlan`）。
- **派生量布局**：`fr.effect` 的输出位置——派生量不算进状态导数，但和步进一起算。

CasADi 程序产物在同一共享图保存 continuous、discrete、constrain、flow 和实际可用的 observe 入口，flow 的运行时时长不参与编译身份。NumPy 与 JAX 从保存的生成模块恢复同一流入口。

模型程序版本 5 要求保存准备资源、含逻辑 dtype 的规范描述与完整身份；缺少该闭包的旧模型外壳需要重新生成，纯读取仍可检查其清单与拓扑。底层格式分别有自己的 schema 版本：外层 artifact manifest 是 8；Python plan artifact 的 metadata 和 `plan_summary.json` 是 9，摘要含变量布局；压缩 Rust `CompiledPlan` 的 envelope 写入 12、支持读取 11（`rust/src/ffi/compiled.rs`）。`artifacts/store.py` 与 FFI 解码器在各自边界校验版本；版本不符会拒绝读取，不作跨层兼容推断。

## 诊断的形态

结构问题在 `check.rs` 与后续阶段收集成 `PyDiagnostic`：每条带来源路径与原因。同一检查阶段可以收集多个问题，Python 将错误诊断格式化为 `ValueError` 清单；前置检查失败时不会继续全部后续阶段，声明接口本身也可能即时抛错。

运行期不重复执行模型结构检查。缓存命中时从已校验的产物恢复计划；当前 builder 的规范 IR 参与 system 内容键，因此正常的结构修改会定位到新的缓存目录。需要主动排除缓存影响时使用 `OperationContext(cache="refresh")` 或 `OperationContext(store=None)`，不必把删除产物目录作为每次修改模型的步骤。

## 依赖裁切

`CompileOptions.prune_unused=True` 默认开启 FlyRuler 的执行依赖切片。结构检查先完整运行，之后 NumPy、CasADi、JAX 的 Python 代码生成按各执行入口的存活根组装模块；native、C++ 工程与 PX4 模块从上游已经裁切过的 CasADi 函数集导出，`prune_unused` 只作为它们自身内容键与元数据的一部分，不再单独重算切片。全状态、effects 和顶层导出保留，变量布局中的 `u` / `p` 维度也不变；此切片不做代数化简，也不取代后端自己的优化。

设为 `False` 会令 FlyRuler 的连续、动力学和约束入口保留完整的表达式根集合；步初候选与端点最终求值仍按阶段及观测依赖分开，以免额外求值另一阶段的候选或 effects。`model.target_program.description.prune_unused` 记录该选择。`model.optimization` 从 Rust 原始计划计算只读报告：`entries` 分别给出入口的 `entry`、总根数 `total` 和保留根数 `retained`；`removed_roots` 给出没有被任一执行入口依赖的路径与原因。计数单位是表达式根，不是目标后端的操作数或机器指令。

任一执行入口裁掉表达式根时，新编译会发出一条 `RuntimeWarning`，命中 program 缓存时不重复警告。警告中的 unused branch 数是跨所有入口都不可达的独立分支数；entry expression root 数按入口分别累计，同一路径可能被多次计数，因此全局死分支数为零时也可能因入口专属切片而报警。`OptimizationReport.removed_roots` 给全局独立死分支，`entries` 给各入口切片前后的根数；它们都不是 SSA 指令计数。`prune_unused` 纳入 program 缓存键，开启与关闭切片不会共用产物；保存与回读保留设置，生成新目标继承模型程序设置。旧 artifact schema 不兼容时要求重新编译。

### 切片怎么算

`execution_slice.rs` 的 `build_execution_slices` 为一次编译算出八个切片，各自由一组根出发做依赖回溯：

| 切片 | 根集合 |
| --- | --- |
| `dynamics` | 各块的全部动力学条目 |
| `transition` | 各块的全部 `next_step` 条目 |
| `start_transition` | `sample_at="start"` 的更新目标及其依赖 |
| `end_transition` | `sample_at="end"` 或未声明阶段的更新目标及其依赖 |
| `constraint` | 各块的全部约束条目 |
| `observation` | 顶层 `output_routes` 指向的输出端口，加上全部 effects |
| `continuous` | dynamics 与 transition，再并入 observation 的根 |
| `full` | 状态输出、输入输出、动力学、更新、约束与 effects 的全部根 |

回溯规则：读一条根的表达式，收集它引用到的信号；引用到块输入端口时把端口名记进该块的 `input_routes`，并把引用路由到端口背后的物理来源；来源若是另一个块的输出，就把那个输出当作新根继续回溯；状态、参数、资源与根系统输入信号终止回溯。每个「块 + 名字 + 根类型」只访问一次，遍历规模与表达式引用数线性相关。

切片带两条不变量：`finish` 按计划原有的 `contexts` 顺序输出块，所以切片既依赖闭合、又与完整计划保持同一调度顺序，裁切只减少计算量而不改变执行语义；`full` 切片始终完整保留，`model.optimization` 的统计与后端能力校验都建立在同一份切片数据上。`PyCompiledPlan` 把 `full_slice`、`continuous_slice`、`start_transition_slice`、`end_transition_slice` 与其余四个切片一起暴露给 Python 侧（`PyExecutionSlice`、`PyBlockExecutionSlice`）。

## 缓存与产物键

compiler按阶段组织身份，`artifacts/store.py` 提供通用内容键、定位与文件事务：

- 底层计划身份覆盖规范声明IR与Rust编译器实现；模型程序身份还包含布局、ModelSettings、源资产及准备资源。
- 目标身份覆盖模型程序、目标配置、CompileOptions、提供者修订与生成实现；`prune_unused` 属于目标生成，不改变已准备ModelProgram的数值设置。
- `cache="reuse"` 复用有效目标并跳过lowering/扩展构建；native在查找目标前仍需探测工具链。`"refresh"` 强制重建，`"readonly"` 缺失时失败。
- `compilation_report` 的 `cache_hit` 事件说明本次复用，绑定已有目标不运行编译或工具链。

封口IR先由Rust导出为Python字典，在Rust边界处理payload摘要和会话级 `expr_id`，避免Python递归重建整个图。规范结果在本次 `prepare` 内固定，计划缓存身份与 `ModelProgram.system_ir` 消费同一来源。后续 `prepare` 针对传入的ModelDeclaration重新计算，不依赖活动builder或跨调用可变缓存。实现指纹变化会使对应阶段缓存失效。FFI私有入口 `_artifact_schema(include_exprs=..., canonical=True)` 返回规范形式，默认 `canonical=False` 保留含会话ID的调试形式；底层PyIrBuilder与封口PySystemIr都支持此内部检查。

`prepare` 负责规范 IR、模型身份和计划缓存；`compile` 的报告从目标生成开始，不包含已经完成的声明与准备耗时。当前报告中的 `program` 记录目标缓存命中或生成，`artifact` 记录发布；native 另记录符号 lowering、C 生成和工具链阶段。没有持久 store 时也发布临时目标，由对象持有其生命周期。阶段事件可能嵌套，不能将全部事件耗时再与 `total_seconds` 相加。

### 各后端的编译边界

| 阶段 | 入口 | 工作内容 |
| --- | --- | --- |
| 声明构建 | `System.build` | 执行声明并形成 IR；不执行仿真 |
| 模型准备 | `compiler.prepare` | 规范 IR、模型身份、Rust 检查与规划，发布闭合模型程序；计划缓存命中时复用计划 |
| 目标生成 | `compiler.compile` | 校验活算子能力、扫描资源并生成目标文件；目标缓存命中时跳过生成 |
| 产物发布 | `compiler/_generation.py` / `projects.py` 调用 artifacts 存储事务 | 编排目标或工程生成，提交完整文件与清单；不创建运行实例 |
| 数值绑定 | `runtime.bind` | NumPy/JAX 执行生成模块并绑定算子；CasADi 恢复符号图与数值适配器；native 加载二进制并分配工作区 |
| 设备编译 | JAX 显式 JIT | tracing → Jaxpr → StableHLO → XLA executable；不包含在 FlyRuler 的 `compile` 或 `bind` 中 |
| 本机转换 | native / native batch 的目标生成 | 从 CasADi 图生成 C 与包装代码，执行 CMake configure、C/C++ 编译与链接；不加载生成模块 |

NumPy/JAX 的目标生成只写源码，模块执行发生在绑定阶段。CasADi 目标生成需要执行符号构建代码，但不运行 CMake，也不创建数值运行实例。固定模型的仿真或部署可直接 `runtime.bind(path)`，恢复已保存目标，不再执行声明或目标生成；JAX 绑定模块不等于恢复 XLA executable。C++/PX4 工程由 `projects.export` 独立导出，其最终构建由工程工具链完成。

能力校验和活资源扫描按 `(kind, expr_id)` 跳过同一 Block 内共享子树的副本，每个 Block 与 Jacobian 查询都有独立访问集合。包装 signal 与内层 expr 可以共享 ID，因此不能只按 ID 跳过。裁切范围和首次错误路径保持原有遍历顺序。

native 的 cubic 冷转换保留可持久化的标准符号图，再从 plan 生成用于 C 的融合图；同一 plan 的两条路径复用能力校验、活资源集合和各 Block / phase 的原始 SSA。固定资源布局和共享轴几何身份由 `_ResourceCatalog` 复用；后端初始化源码、CasADi Function 与临时内核仍分别构建；共享分析不包含坐标、RHS 或 RK4 stage 的运行期值。分析仅由当前生成操作的局部变量显式持有，运行函数集不携带它，也不写入 artifact；从缓存恢复后需要构建融合图时会新建分析。分析、函数构建和临时内核编译都发生在 CMake 之前。native batch 另增加批量包装与 OpenMP 设置。C++ / PX4 导出生成工程，其最终编译由导出的工程工具链负责。

native 的生成器和 CMake defines 由 `targets.NativeBuildOptions` 保存，标量与批量 target 通过 `build` 字段共享；并发数、构建详细输出和流式日志归 `OperationContext`。`compiler/_native.py` 将内容配置传给 configure，将操作配置用于 build 调度与输出。缓存键与 manifest 使用同一份工具链输入快照，包含显式配置、环境 flags、C/C++ 工具身份与 toolchain 文件内容摘要；调度和日志设置不参与内容键。具体入口见[构建设置](/guide/components/core/05-codegen#cmake-构建设置)。

GTM cubic 的编译对照数据保存在 `packages/fly_ruler/benchmarks/compilation/2026-10-13.json`：独立进程、RK4 / 10 ms、CPU / FP64，分别记录冷编译、缓存命中、直接加载与 JAX 首次 JIT。源码优化前后固定 CPU8，CMake 一任务 / 两任务对照使用两个独立物理核，每组取三次中位数；CPU 亲和性不等于主机独占。三步优化的补充对照在 `packages/fly_ruler/benchmarks/compilation/2026-10-13-three-steps.json`：以第一批完成状态为基线，五个后端分别测三次，另保留 native 每个中间步骤的三次观测；CMake 固定单任务，未叠加并行构建的收益。数据附探针源码、源码指纹和规范 IR 键对照。函数边界测量的父阶段包含其子阶段，不能把所有列直接相加。

## 改这一层要注意什么

- **新增计划字段**：同步 Rust 的 `plan.rs` 与 Python 侧读计划的代码（`runtime/variable.py`、`runtime/instance.py`、各 lowering），并把 schema 版本加一。
- **新增静态检查**：写进 `check.rs` 并补 Rust 测试；不要用 Python 侧检查替代。
- **新增根种类或执行入口**：`execution_slice.rs` 的 `RootKind`、各类切片的根集合与 `model/layout.py` 的报告统计要一起改，并同步 FFI 的 `PyExecutionSlice` 字段与 `COMPILED_PLAN_SCHEMA_VERSION`。
- **不要绕过计划**：lowering 或运行时如果直接读声明，就会在缓存命中时行为不一致。
- **保持诊断可读**：诊断文案面向使用者，要带完整路径。

## 验证

分阶段采样的窄回归为 `just test-python-one tests/core/test_discrete_sampling.py`：最小反例区分 start/end，混合规则交叉读取旧状态，非自治输入确认时间与命令保持，嵌套生产者检查依赖闭包，另覆盖投影顺序、JAX JIT 梯度、保存加载与导出执行。关闭依赖裁切也必须保持相同的更新语义。

| 命令 | 覆盖 |
| --- | --- |
| `just _test-rust` | 检查、物化、布局、调度与雅可比规划的 Rust 测试 |
| `just test` | 编译各目标分支与产物归档 |
| `just test-python-one tests/core/codegen` | 生成代码的行为（`tests/core/codegen`） |

## 深入源码

[检查、布局与执行计划](08-plan-pipeline.md) 展开检查、物化、调度与计划的数据流；[诊断与开发验证](12-diagnostics-verification.md) 说明错误定位与回归选择。

## 相关页面

- [声明与 IR](02-declaration-ir.md)：计划的上游
- [后端与代码生成](04-backends-codegen.md)：计划如何变成代码
- [运行时与产物](05-runtime-artifacts.md)：计划如何变成视图与函数
