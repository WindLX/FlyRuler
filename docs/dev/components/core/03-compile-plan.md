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

## Python 侧的编译器

`python/fly_ruler_core/compiler/compiler.py` 是编译门面：

| 入口 | 说明 |
| --- | --- |
| `CompilerSpec` | 编译设置：`dt`、`integrator`、`so3_integrator`、`casadi`、`prune_unused`、`artifact_dir`、`cache_policy`、`verbosity`、`color`，`__post_init__` 负责校验；依赖切片默认开启 |
| `Compiler.compile(source, *, target=...)` | 按 target 分派到内置后端或自定义后端；重载签名对应 NumPy、JAX、CasADi、Torch、Native 与通用 `Backend` |
| `Compiler.convert(model, *, target=NativeTarget)` | 把已有的 CasADi 模型转成 native 标量或批量模型，不重新走声明期 |
| `Compiler.save` / `inspect` / `load` | 产物归档与回读，实现在 `artifacts/io.py` 与 `compiler/model_loading.py` |

NumPy、JAX 与自定义 Python 后端直接共用 `_compile_backend_model` / `_compile_program`，CasADi 与 native 分支再装配各自的模型和目标。内置 CasADi 的配置通过惰性后端工厂注入，Block 编译规则归 `codegen/casadi/blocks.py`；缓存和 bundle 的后端恢复共用 `compiler/program_loading.py`。诊断格式化在 `_format_compiler_diagnostics`，抛给用户的是一份可读清单。

## 计划里有什么

`PyCompiledPlan` 是编译的唯一事实源，包含：

- **变量空间**：状态、状态导数、离散状态、输入、参数、输出与派生量的路径、维度、dtype 与单位；运行时视图 `VariableView` 直接读它。
- **向量布局**：每个变量在扁平向量里的 `start`/`stop` 与切片（`layout.rs`、`VariableInfo`）。
- **执行顺序**：块与表达式的调度顺序，`ModelDescription.execution_order` 会把它暴露给用户。
- **切片计划**：每个执行入口需要读写哪一段向量，并为代码生成确定依赖闭包。
- **雅可比计划**：`fr.jacobian` 声明的查询在编译期落成具体计划（`PyJacobianPlan`）。
- **派生量布局**：`fr.effects` 的输出位置——派生量不算进状态导数，但和步进一起算。

CasADi 程序产物保存 continuous、discrete、constrain 与 flow 四个函数，flow 的运行时时长不参与编译身份。NumPy 与 JAX 从保存的生成模块恢复同一流入口。

这三层格式分别有自己的 schema 版本：外层 artifact manifest 是 5；Python plan artifact 的 metadata 和 `plan_summary.json` 是 9，摘要含变量布局；压缩 Rust `CompiledPlan` 的 envelope 是 11（`rust/src/ffi/compiled.rs`）。`artifacts/store.py` 与 FFI 解码器在各自边界校验版本；版本不符会拒绝读取，不作跨层兼容推断。

## 诊断的形态

结构问题在 `check.rs` 与后续阶段收集成 `PyDiagnostic`：每条带来源路径与原因。同一检查阶段可以收集多个问题，Python 将错误诊断格式化为 `ValueError` 清单；前置检查失败时不会继续全部后续阶段，声明接口本身也可能即时抛错。

运行期不重复执行模型结构检查。缓存命中时从已校验的产物恢复计划；当前 builder 的规范 IR 参与 system 内容键，因此正常的结构修改会定位到新的缓存目录。需要主动排除缓存影响时使用 `cache_policy="rebuild"` 或 `"off"`，不必把删除产物目录作为每次修改模型的步骤。

## 依赖裁切

`CompilerSpec.prune_unused=True` 默认开启 FlyRuler 的执行依赖切片。结构检查先完整运行，之后 NumPy、CasADi、JAX 与 Torch 的 Python 代码生成按各执行入口的存活根组装模块；native、C++ 工程与 PX4 模块从上游已经裁切过的 CasADi 函数集导出，`prune_unused` 只作为它们自身内容键与元数据的一部分，不再单独重算切片。全状态、effects 和顶层导出保留，变量布局中的 `u` / `p` 维度也不变；此切片不做代数化简，也不取代后端自己的优化。

设为 `False` 会令 FlyRuler 的连续、动力学和约束入口保留完整的表达式根集合；步初候选与端点最终求值仍按阶段及观测依赖分开，以免额外求值另一阶段的候选或 effects。`model.settings.prune_unused` 记录该选择。`model.optimization` 从 Rust 原始计划计算只读报告：`entries` 分别给出入口的 `entry`、总根数 `total` 和保留根数 `retained`；`removed_branches` 给出没有被任一执行入口依赖的路径与原因。计数单位是表达式根，不是目标后端的操作数或机器指令。

任一执行入口裁掉表达式根时，新编译会发出一条 `RuntimeWarning`，命中 program 缓存时不重复警告。警告中的 unused branch 数是跨所有入口都不可达的独立分支数；entry expression root 数按入口分别累计，同一路径可能被多次计数，因此全局死分支数为零时也可能因入口专属切片而报警。`OptimizationReport.removed_branches` 给全局独立死分支，`entries` 给各入口切片前后的根数；它们都不是 SSA 指令计数。`prune_unused` 纳入 program 缓存键，开启与关闭切片不会共用产物；保存与回读保留设置，`Compiler.convert` 继承输入模型设置。旧 artifact schema 不兼容时要求重新编译。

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

内容寻址存储（`artifacts/store.py`）按内容键决定复用：

- 键由系统 IR、编译设置（`dt`、integrator 等）与后端标识共同决定；
- `prune_unused` 参与 program 键；
- `cache_policy="reuse"` 命中即跳过 lowering；`"rebuild"` 强制重算；
- `compilation_report` 里的 `cache_hit` 事件说明这一次是复用还是重算——排障时先看它。

完整 IR 先由 Rust 导出为 Python 字典，再在 Rust 边界原位处理 payload 摘要和会话级 `expr_id`；避免 Python 对每个节点递归调用并重建整棵字典。规范结果只在本次 `compile` 内复用：缓存定位与 `model.inspect.system_ir` 消费同一份结果。后续 `compile` 仍从当前 builder 重新计算，不保留跨调用的可变对象缓存。这个转换不改变 system、plan 或 program 的内容键格式，也不改变 artifact schema；实现指纹变化仍会使依赖实现的 plan / program 缓存失效。FFI 私有入口 `_artifact_schema(include_exprs=..., canonical=True)` 返回规范形式，默认 `canonical=False` 保留含会话 ID 的调试形式，`PyIrBuilder` 与 `PySystemIr` 均支持。

`cache_lookup` 计量规范 IR 与 system/plan 身份；`program_identity` 单独计量取得 plan 后的活调用绑定、后端实现指纹与 program 身份；`inspection` 事件计量模型检查信息的组装。开启缓存时 inspection 复用定位结果；`cache_policy="off"` 没有缓存定位阶段，规范 IR 的成本归入 inspection。事件是总耗时的组成部分，不应再与 `total_seconds` 相加。

### 各后端的编译边界

| 阶段 | 消费者 | 工作内容 |
| --- | --- | --- |
| 声明构建 | 全部后端 | `System.build` 执行声明并形成 IR；发生在 `Compiler.compile` 计时之前 |
| 缓存定位 | 全部后端 | 规范化 IR 与 system/plan 内容键；取得 plan 后另计活调用绑定与 program 身份 |
| 计划编译 | 全部后端 | Rust 检查、物化、布局、调度、切片与 Jacobian 规划；命中计划或程序缓存时跳过 |
| 分析与源码生成 | 全部后端 | 能力校验、资源扫描、表达式处理、生成 Python；命中程序缓存时跳过 |
| 模块初始化 | 全部后端 | Python 字节码编译、执行模块、初始化资源；CasADi 冷编译另构建符号 Function |
| 产物发布与 inspection | 全部后端 | 保存计划、源码、资源和函数，组装模型检查信息 |
| 设备编译 | JAX 显式 JIT | tracing → Jaxpr → StableHLO → XLA executable；不包含在 FlyRuler 的 `compile` 或 `load` 中 |
| 本机转换 | native / native batch | 从 CasADi 模型进行 cubic 融合降低、生成 C 和包装代码、CMake configure、C/C++ 编译与链接 |

NumPy 和 Torch 的生成模块可以直接执行；Torch 默认使用 eager 张量运算，不自动调用 `torch.compile`。CasADi 普通编译不运行 CMake，后续 AD、C JIT 和 native 转换应单独测量。固定模型的仿真或部署可直接 `Compiler.load(path, target=...)`，它恢复已保存产物，不再构建声明或定位当前 builder 的缓存；JAX 加载模块不等于加载 XLA executable。

能力校验和活资源扫描按 `(kind, expr_id)` 跳过同一 Block 内共享子树的副本，每个 Block 与 Jacobian 查询都有独立访问集合。包装 signal 与内层 expr 可以共享 ID，因此不能只按 ID 跳过。裁切范围和首次错误路径保持原有遍历顺序。

native 的 cubic 冷转换保留可持久化的标准符号图，再从 plan 生成用于 C 的融合图；同一 plan 的两条路径复用能力校验、活资源集合和各 Block / phase 的原始 SSA。固定资源布局和共享轴几何身份由 `ResourceCatalog` 复用；后端初始化源码、CasADi Function 与临时内核仍分别构建；共享分析不包含坐标、RHS 或 RK4 stage 的运行期值。分析由 `BackendProgram` 与编译 inspection 私有持有，运行函数集不携带它，也不写入 artifact；从缓存恢复后需要构建融合图时会新建分析。分析、函数构建和临时内核编译都发生在 CMake 之前。native batch 另增加批量包装与 OpenMP 设置。C++ / PX4 导出生成工程，其最终编译由导出的工程工具链负责。

native 构建选项集中在 `targets.NativeBuildOptions`，标量与批量 target 通过 `build` 字段共享；`codegen/casadi/builder.py` 将配置变量传给 configure，将并发数与 verbose 传给 build。缓存键与 manifest 使用同一份工具链输入快照，包含显式配置、环境 flags、C/C++ 工具身份与 toolchain 文件内容摘要；调度和日志设置不参与内容键。具体入口见[构建设置](/guide/components/core/05-codegen#cmake-构建设置)。

GTM cubic 的编译对照数据保存在 `packages/fly_ruler/benchmarks/compilation/2026-10-13.json`：独立进程、RK4 / 10 ms、CPU / FP64，分别记录冷编译、缓存命中、直接加载与 JAX 首次 JIT。源码优化前后固定 CPU8，CMake 一任务 / 两任务对照使用两个独立物理核，每组取三次中位数；CPU 亲和性不等于主机独占。三步优化的补充对照在 `packages/fly_ruler/benchmarks/compilation/2026-10-13-three-steps.json`：以第一批完成状态为基线，五个后端分别测三次，另保留 native 每个中间步骤的三次观测；CMake 固定单任务，未叠加并行构建的收益。数据附探针源码、源码指纹和规范 IR 键对照。函数边界测量的父阶段包含其子阶段，不能把所有列直接相加。

## 改这一层要注意什么

- **新增计划字段**：同步 Rust 的 `plan.rs` 与 Python 侧读计划的代码（`runtime/variable.py`、`runtime/model.py`、各 lowering），并把 schema 版本加一。
- **新增静态检查**：写进 `check.rs` 并补 Rust 测试；不要用 Python 侧检查替代。
- **新增根种类或执行入口**：`execution_slice.rs` 的 `RootKind`、各类切片的根集合与 `runtime/optimization.py` 的报告统计要一起改，并同步 FFI 的 `PyExecutionSlice` 字段与 `COMPILED_PLAN_SCHEMA_VERSION`。
- **不要绕过计划**：lowering 或运行时如果直接读声明，就会在缓存命中时行为不一致。
- **保持诊断可读**：诊断文案面向使用者，要带完整路径。

## 验证

分阶段采样的窄回归为 `just test-python-one tests/core/test_discrete_sampling.py`：最小反例区分 start/end，混合规则交叉读取旧状态，非自治输入确认时间与命令保持，嵌套生产者检查依赖闭包，另覆盖投影顺序、JAX JIT、Torch 梯度、保存加载与导出执行。关闭依赖裁切也必须保持相同的更新语义。

| 命令 | 覆盖 |
| --- | --- |
| `just _test-rust` | 检查、物化、布局、调度与雅可比规划的 Rust 测试 |
| `just test` | `Compiler` 各分支与产物归档 |
| `just test-python-one tests/core/codegen` | 生成代码的行为（`tests/core/codegen`） |

## 深入源码

[检查、布局与执行计划](08-plan-pipeline.md) 展开检查、物化、调度与计划的数据流；[诊断与开发验证](12-diagnostics-verification.md) 说明错误定位与回归选择。

## 相关页面

- [声明与 IR](02-declaration-ir.md)：计划的上游
- [后端与代码生成](04-backends-codegen.md)：计划如何变成代码
- [运行时与产物](05-runtime-artifacts.md)：计划如何变成视图与函数
