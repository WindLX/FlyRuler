# 编译与后端

声明只是把模型描述出来，真正能跑的东西是编译产物。`compiler.prepare` 把声明与模型设置固定为模型程序，`compiler.compile` 为目标生成代码，`runtime.bind` 再绑定可执行实例。保存、只读检查与工程导出各有独立入口。

对应示例：`packages/fly_ruler/examples/core/compile.py`（对应当前示例目录里的 `core.compile` 主题）。

## 准备模型与恢复已有程序

`compiler.prepare` 在声明结束后完成结构检查、积分方法解析与资源数学准备，返回 `ModelProgram`。`plan_key` 是底层计划身份，`program_key` 是包括数值设置、实际布局和准备资源的完整身份；不要用计划键代替整个模型程序身份。

保存的模型程序携带资源准备结果，可在没有原建模模块的进程中恢复并生成新目标，不重复求样条。模型程序格式为版本 5。Python 中可以直接构造 `ModelSettings()`；保存后，清单中的 `dt`、`integrator` 和 `so3_integrator` 必须齐全。恢复时若报告 `metadata.settings.dt` 等字段错误，请使用完好的产物或从声明重新准备，不要手填默认值。

如果损坏的只是目标执行契约，而模型计划、设置和资产完好，可用 `program = artifacts.read_program(path)` 恢复数学模型，再用 `compiler.compile(program, target=targets.numpy)` 生成新目标。

## 最小可运行

<<< @/../packages/fly_ruler/examples/core/compile.py#03-compile-1

<<< @/../packages/fly_ruler/examples/core/compile.py#03-compile-2

| 设置对象 | 字段 | 含义 |
| --- | --- | --- |
| `ModelSettings` | `integrator="euler"`、`dt=0.01`、`so3_integrator="rkmk"` | 连续状态积分与离散化步长（秒）；随模型程序保存 |
| `CompileOptions` | `casadi=CasadiOptions()`、`prune_unused=True` | 目标生成策略与依赖裁切 |
| `OperationContext` | `store=None`、`cache="reuse"`、`verbosity="quiet"`、`color=True` | 操作的缓存位置、复用策略与终端输出 |

先 `compiler.prepare(builder, settings=..., context=...)` 得到 `ModelProgram`，再 `compiler.compile(program, target=..., options=..., context=...)` 得到 `TargetProgram`，最后 `runtime.bind(target_program)` 创建可调用的运行实例。三个内置后端由 `targets.numpy`、`targets.casadi`、`targets.jax` 表示；省略目标时使用 CasADi。自定义后端用 `targets.PythonTarget(backend)`。

## CasADi 的 Block 表示

大型矩阵和插值资源适合保留 MX 结构，小型标量计算则可使用 SX。默认 `CasadiOptions(block_mode="auto")` 从同一份声明为每个 Block 选择表示，不需要手写 SX 内核：

<<< @/../packages/fly_ruler/examples/core/casadi_blocks.py#block-policy

`overrides` 的键必须是完整、大小写敏感的 **Block 实例路径**，值只能是 `"mx"` 或 `"sx"`。精确覆盖优先于 `block_mode`；不接受 System 路径、通配符或子树继承。合法但被裁切的 Block 可以覆盖，报告标为 `pruned=True`。强制 SX 遇到没有 SX 生成能力的操作会抛出带 Block 路径及 operation 的 `BackendCapabilityError`，不自动退回 MX。

auto 保守地为矩阵乘法（包括 3×3）、线性求解、插值、稀疏乘积及嵌套系统导数等结构选择 MX；不透明回调或无法估计成本的计算也使用 MX。其余白名单运算按各实际求值阶段内去重后的标量运算数累加：不超过内部预算 1024 使用 SX，超过则使用 MX。参数始终是运行期输入，不根据默认零值删除运算。显式 SX 不受该预算拦截。

`model.target_program.description.block_decisions` 给出 `path`、`mode`、`source`、`reason`、`cost`、`budget` 与 `pruned`，`cost=-1` 表示无法静态估计。最终决策随目标保存，恢复后可直接读取；`block_modes` 从这些决策投影实际参与执行的 Block 表示。`compilation_report` 只记录本次生成或缓存查询的事件和耗时，从路径恢复时为 `None`。

这个设置只影响 CasADi 及其派生 C/native。整机、RHS 和共享积分仍以 MX 装配；原来的 `model.sx`、`model.mx`、`function_set.sx/mx` 和各自变量视图的 `build/read/default` 用法保持不变。内部 Block 表示和调用方符号类型是两件事。可运行示例为 `packages/fly_ruler/examples/core/casadi_blocks.py`。

## 缓存与编译报告

每次 `compile(...)` 都会产出一份 `CompilationReport`：`operation`、`name`、`target` 说明这次编译做了什么，`events` 是分阶段的事件流，`total_seconds` 是总耗时。事件里带着 `stage`、`status`、`message`、`elapsed_seconds` 与 `details`，命中已有产物的事件状态是 `cache_hit`，因此「这次到底编了什么、有没有复用」可以直接从报告里读出来：

<<< @/../packages/fly_ruler/examples/core/compile.py#03-compile-3

`OperationContext.cache` 决定怎么处理已有产物：`"reuse"` 有效命中就复用、缺失或缓存损坏才生成；`"refresh"` 每次重编；`"readonly"` 只允许复用、缺失即失败。`store=None` 不使用持久缓存。想让 report 更啰嗦，把 `verbosity` 调成 `"detailed"`，编译过程会按阶段打印进度。

`program` 记录目标生成或缓存命中，`artifact` 记录发布，native 另有 CasADi lowering、C 发射与 CMake 阶段。准备、生成和绑定是不同操作：绑定已有目标不补造编译耗时。各事件属于总耗时的组成部分，不能再与 `total_seconds` 相加。

## 保存、检查与恢复产物

编译后的模型可以落盘成一个 artifact，之后再从磁盘恢复：

<<< @/../packages/fly_ruler/examples/core/compile.py#03-compile-4

`artifacts.save(program_or_target, output_dir=...)` 返回保存目录的 `Path`。`artifacts.open(path).describe()` 读取模型、目标与设置摘要；`.topology()` 只读拓扑；`artifacts.read_program(path)` 恢复模型程序。`artifacts.read_target(path)` 只恢复目标文件与事实；目标产物用 `runtime.bind(path)` 绑定执行，目标与数值设置来自产物本身，不需要重新构造编译器或传入同一份配置。

只想知道步长或初值时，用 `info = artifacts.open(path).describe()`，然后读取 `info.settings.dt`（秒）和 `info.initial_values["x"]`。变量的路径、单位和形状分别在 `info.spaces["x"].variables` 每项的 `path`、`unit` 和 `dim`。这些值是只读的；需要发送 JSON 时用 `info.to_json()`。

想在执行前检查目标，用 `target = artifacts.read_target(path)`。`target.description.entries["discrete"]` 给出离散入口的参数和结果；`target.description.operator_requirements` 列出实际使用的算子、修订和能力。如果搬到另一种机器架构，native 目标仍能读取；`runtime.bind(target)` 会在加载扩展前指出 ABI 不匹配。

模型程序可以独立保存，用于以后生成支持的目标；目标程序另外携带已有生成结果与运行要求。保存不会记录调用方当前的 `x/xd/u/p`，不是仿真 checkpoint。旧公共格式直接拒绝，不做兼容推断。

CasADi 目标保存共享函数图，恢复时直接反序列化，不重新执行声明、重建 Block 函数或拟合资源；完全降低的 CasADi/native 目标不要求重新注册历史提供者。NumPy、JAX 目标恢复生成模块，按 `requirements.runtime.operators` 显式注册实际需要绑定的提供者。`requirements.runtime.environment` 记录运行环境；`requirements.generation.operators` 则用于模型再次编译或导出中的表达式生成，不能混作运行前提。已有 CasADi 目标在既没有活资源、也没有非空 literal 载荷时，可以[直接复用保存图导出](05-codegen.md#从保存的-casadi-目标继续导出)；需重新 lowering 的分支仍检查生成需求。

程序身份只依赖实际保留的用户算子：未使用的 `call` 被裁切后，其 provider 改 revision 不会让该程序失效；保留调用的修订变化仍会触发重编译。

模型固定后的重复仿真或部署可以直接加载已保存 artifact，省去声明构建和当前 IR 的缓存定位；开发中需要自动识别声明变化时继续使用 `compile`。JAX 的 artifact 保存生成模块，首次显式 JIT 的 tracing、lowering 和 XLA 编译需另行计时。

## 依赖裁切与优化报告

声明里写下的表达式不一定都会进入结果：某个块里的中间量可能既不参与状态导数，也不参与更新、约束、顶层导出或 effects，只是调试或早期建模留下的支路。默认开启的 `prune_unused` 让代码生成阶段只保留 `continuous`、`dynamics`、`transition`、`constraint` 与 `observation` 这些执行入口依赖闭包里的表达式根。

裁切不动任何对外契约：完整结构校验照旧执行，所有状态、effects、顶层导出、变量路径、shape、存储顺序以及 `u` / `p` 向量槽位都保留，因此裁切前后同一次仿真的数值结果一致，差别只在生成代码里少算了哪些东西。它也不做代数化简，只关闭 FlyRuler 自己的依赖切片，NumPy、CasADi、JAX 与 C++ 编译器各自的优化照常进行。

用同一份 IR 分别开、关这个开关，就能看到报告与生成源码的差别：

<<< @/../packages/fly_ruler/examples/core/compile.py#03-compile-5

`program.analysis` 是模型本身的依赖事实，不受裁切开关影响。生成后的 `target.description.optimization` 固定实际策略，`model.optimization` 直接转发它。`enabled` 表示全局裁切开关；`entries` 中每项提供入口名、`strategy`、`total`、`roots` 与派生的 `retained`。关闭全局裁切后，普通入口采用 `all`，`observe` 仍然采用 `slice`；全局 `removed_roots` 变空。根包含 `block_path`、`kind`、`name`，`path` 只是展示名称；同一个状态的动力学和约束可以同名，不能只按路径合并。源码字节数不是实际计算量的判据。

几个容易混淆的点：

- 计数单位是**表达式根**，不是后端指令。警告里的分支数是全局独立死分支数，入口根数是各入口裁切数之和，同一条路径可能跨入口重复计数。
- 启用全局裁切且至少一个入口移除了根时，新编译会发出一条 `RuntimeWarning`；即使 `removed_roots` 为空，也可能存在入口专属裁切。缓存命中时报告仍然可用，但不重复发警告。
- 死分支上出现当前后端不支持的算子不会报错；只有仍然存活的分支才会触发 `BackendCapabilityError`。
- 未被使用的 Jacobian 查询会被一并裁掉，被使用的查询则作为根保留。
- `prune_unused` 参与 program 缓存键与产物元数据，开与关不会共用产物。

## 边界与常见坑

| 现象 | 先查什么 |
| --- | --- |
| `cache="readonly"` 下报产物缺失 | 这正是该策略的语义：只复用、不重编；换 `"reuse"` 或 `"refresh"` |
| 改了声明但结果没变 | 默认 `"reuse"` 按声明内容、编译器设置与后端内容做键；确认改动进了 `System.build()`，或临时用 `"refresh"` |
| 想知道这次编译复用了什么 | 读 `model.compilation_report.events`，看 `cache_hit` 事件与各阶段耗时 |
| 收到 `FlyRuler pruned ...` 警告 | 至少一个执行入口裁掉了未使用表达式根；全局移除根列表可能为空。查 `model.optimization.entries` 的 `total` / `retained` 与 `removed_roots`，警告里的入口根数按入口累加，不是后端指令数量 |
| `compilation_report` 是 `None` | 从路径绑定没有编译过程；保存的 Block 决策从 `target_program.description.block_decisions` 读取 |
| JAX 策略没生效 | `configure_jax_runtime(...)` 是进程级设置；JAX 默认 float32，FlyRuler 不自动开 x64。需要 float64 时，在首次导入 JAX 前显式设置 `enable_x64=True` |
| JAX 与高精度参考有差异 | JAX 默认 float32；转成 NumPy float64 不会恢复已舍入精度。参考要求 float64 时，按误差预算显式启用 x64 |
| 产物目录越积越多 | 用明确的 store 管理缓存；不需要持久缓存时使用 `OperationContext(store=None)` |

## 这一章用到的 API

- [CasADi Block 策略](/api/core/codegen/options)：`CasadiOptions`
- [编译器与编译计划](/api/core/compiler/index)：`prepare`、`compile`、`ModelSettings`、`CompileOptions`、`OperationContext`
- [编译进度与报告](/api/core/operation)：`CompilationReport`、`CompilationEvent`、`CompilationVerbosity`
- [后端与目标](/api/core/targets)：`targets.numpy`、`targets.casadi`、`targets.jax`、`PythonTarget`
- [后端实现](/api/core/backends)：`backends.numpy` 等后端对象
- [编译产物](/api/core/artifacts/index)：`save`、`open`、`read_program`、`read_target`、`read_project` 与 artifact 元数据
- [运行时与模型报告](/api/core/runtime/)：`OptimizationReport`、`EntryOptimization`、`RemovedBranch`
- [JAX 运行期策略](/api/core/runtime/jax_config)：`JaxRuntimePolicy`、`configure_jax_runtime`
- 概念页[编译与后端](/guide/concepts/compilation)：缓存策略、产物目录与跨后端差异
