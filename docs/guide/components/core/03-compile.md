# 编译与后端

声明只是把模型描述出来，真正能跑的东西是编译产物。`fr.Compiler` 接收一个 `CompilerSpec`，把 `System.build(...)` 生成的顶层 IR 编译成某个后端上的 `CompiledModel`；缓存策略、进度报告和产物保存都挂在同一条流程上。

对应示例：`packages/fly_ruler/examples/core/compile.py`（对应当前示例目录里的 `core.compile` 主题）。

## 最小可运行

<<< @/../packages/fly_ruler/examples/core/compile.py#03-compile-1

<<< @/../packages/fly_ruler/examples/core/compile.py#03-compile-2

| 字段 | 默认值 | 含义 |
| --- | --- | --- |
| `integrator` | `"euler"` | 连续状态的积分方法名 |
| `so3_integrator` | `"rkmk"` | SO(3) 状态的积分方式，可选 `"rkmk"` 或 `"projected"` |
| `dt` | `0.01` | 离散化步长，单位为秒 |
| `artifact_dir` | `build/flyruler` | 编译产物的根目录 |
| `cache_policy` | `"reuse"` | 产物复用策略：`"reuse"`、`"rebuild"`、`"readonly"`、`"off"` |
| `verbosity` | `"quiet"` | 编译进度输出级别 |
| `color` | `True` | 终端输出是否着色 |
| `casadi` | `CasadiOptions()` | CasADi Block 的自动表示与精确路径覆盖 |
| `prune_unused` | `True` | 是否按执行依赖裁切未使用的计算分支 |

`compiler.spec` 可以回读全部字段。四个内置后端分别由 `fr.targets.numpy`、`fr.targets.casadi`、`fr.targets.jax`、`fr.targets.torch` 表示，也可以用 `fr.targets.PythonTarget(fr.backends.numpy)` 这样显式构造；`fr.targets.TorchTarget(device=..., dtype=...)` 为单个 PyTorch 模型指定设备与精度。`fr.backends.numpy.name` 给出后端的名字，用于打印与断言。同一份 IR 可以编译成多个后端的模型，声明代码完全不用改。省略 `target` 时使用 CasADi。

PyTorch 是第四个后端，走同一份 IR 与同一条编译流水线，只是 lowering 到 eager 的 `torch` 代码。设备与精度写在目标上、只属于这一个模型：`fr.targets.torch` 是 CPU、float32，`fr.targets.TorchTarget(device="cuda", dtype="float64")` 是 CUDA 双精度，同一进程里两者可以并存。它不需要 JAX 那样的进程级配置，设备与精度进入产物缓存键，加载产物时要与保存时一致。生成的模型保留自动微分依赖，`fr.jacobian` 声明的系统 Jacobian 可以直接接 `torch.func.jacrev` 或 `torch.autograd.grad` 做外层求导，不需要 `torch.compile`。

## CasADi 的 Block 表示

大型矩阵和插值资源适合保留 MX 结构，小型标量计算则可使用 SX。默认 `CasadiOptions(block_mode="auto")` 从同一份声明为每个 Block 选择表示，不需要手写 SX 内核：

<<< @/../packages/fly_ruler/examples/core/casadi_blocks.py#block-policy

`overrides` 的键必须是完整、大小写敏感的 **Block 实例路径**，值只能是 `"mx"` 或 `"sx"`。精确覆盖优先于 `block_mode`；不接受 System 路径、通配符或子树继承。合法但被裁切的 Block 可以覆盖，报告标为 `pruned=True`。强制 SX 遇到没有 SX 生成能力的操作会抛出带 Block 路径及 operation 的 `BackendCapabilityError`，不自动退回 MX。

auto 保守地为矩阵乘法（包括 3×3）、线性求解、插值、稀疏乘积及嵌套系统导数等结构选择 MX；不透明回调或无法估计成本的计算也使用 MX。其余白名单运算按各实际求值阶段内去重后的标量运算数累加：不超过内部预算 1024 使用 SX，超过则使用 MX。参数始终是运行期输入，不根据默认零值删除运算。显式 SX 不受该预算拦截。

`model.compilation_report.events` 中的 `casadi_block` 事件给出 `path`、`mode`、`source`、`reason`、`cost`、`budget` 与 `pruned`，`cost=-1` 表示无法静态估计。配置、策略版本和最终决策随 artifact 保存；改变配置不会误命中原缓存，加载后仍能回读决策，加载报告的总编译耗时为零。

这个设置只影响 CasADi 及其派生 C/native。整机、RHS 和共享积分仍以 MX 装配；原来的 `model.sx`、`model.mx`、`function_set.sx/mx` 和各自变量视图的 `build/read/default` 用法保持不变。内部 Block 表示和调用方符号类型是两件事。可运行示例为 `packages/fly_ruler/examples/core/casadi_blocks.py`。

## 缓存与编译报告

每次 `compile(...)` 都会产出一份 `CompilationReport`：`operation`、`name`、`target` 说明这次编译做了什么，`events` 是分阶段的事件流，`total_seconds` 是总耗时。事件里带着 `stage`、`status`、`message`、`elapsed_seconds` 与 `details`，命中已有产物的事件状态是 `cache_hit`，因此「这次到底编了什么、有没有复用」可以直接从报告里读出来：

<<< @/../packages/fly_ruler/examples/core/compile.py#03-compile-3

`cache_policy` 决定怎么处理已有产物：`"reuse"` 命中就复用、缺失才编；`"rebuild"` 每次重编；`"readonly"` 只允许复用、缺失即失败；`"off"` 关闭产物缓存。想让 report 更啰嗦，把 `verbosity` 调成 `"detailed"`，编译过程会按阶段打印进度。

`cache_lookup` 包括当前 IR 规范化与 system/plan 身份；取得 plan 后，`program_identity` 单独记录活用户算子绑定、后端实现指纹和 program 身份。`inspection` 是检查信息组装，复用已有规范 IR 与准备结果；命中缓存仍需核对当前声明的身份。各事件属于总耗时的组成部分，不能再与 `total_seconds` 相加。

## 保存、检查与恢复产物

编译后的模型可以落盘成一个 artifact，之后再从磁盘恢复：

<<< @/../packages/fly_ruler/examples/core/compile.py#03-compile-4

`compiler.save(model, output_dir=...)` 返回 artifact，`artifact.path` 是落盘位置；`compiler.inspect(path)` 读回元数据，里面记着 `kind`、`backend`、`target`、`batch_size` 与 `settings`；`compiler.load(path, target=...)` 按给定后端把模型恢复出来，返回的 `CompiledModel` 与刚编译出来的用法完全一致。恢复时须指定保存时的后端与目标；不匹配会明确报错，不会重新编译。

`prune_unused` 会随数值设置保存并参与编译产物键；`Compiler.convert` 从 CasADi 模型转换时继承原模型的设置。旧 schema 产物不做兼容推断，加载时报错并要求重新编译。

CasADi artifact 额外保存 `ArtifactFile.CASADI_FUNCTION_GRAPH` 指向的 `function_graph.casadi`：四个入口在同一个序列化流中保存，恢复后仍共享 RHS、积分和资源函数。原来的 `continuous.casadi`、`constrain.casadi`、`discrete.casadi`、`flow.casadi` 保留，仍可分别用 `casadi.Function.load(...)` 读取；需要保留跨入口共享关系时使用 `compiler.load(...)`。缓存命中与直接加载使用同一恢复流程：核对算子要求后直接读取保存的函数图和参数，不再执行生成 Python 源码、重新构建 Block 函数或重新拟合资源。CasADi bundle 可以不带生成源码；NumPy、JAX 和 Torch 则恢复保存的生成模块。

程序身份只依赖实际保留的用户算子：未使用的 `call` 被裁切后，其 provider 改 revision 不会让该程序失效；保留调用的修订变化仍会触发重编译。

模型固定后的重复仿真或部署可以直接加载已保存 artifact，省去声明构建和当前 IR 的缓存定位；开发中需要自动识别声明变化时继续使用 `compile`。JAX 的 artifact 保存生成模块，首次显式 JIT 的 tracing、lowering 和 XLA 编译需另行计时。

## 依赖裁切与优化报告

声明里写下的表达式不一定都会进入结果：某个块里的中间量可能既不参与状态导数，也不参与更新、约束、顶层导出或 effects，只是调试或早期建模留下的支路。默认开启的 `prune_unused` 让代码生成阶段只保留 `continuous`、`dynamics`、`transition`、`constraint` 与 `observation` 这些执行入口依赖闭包里的表达式根。

裁切不动任何对外契约：完整结构校验照旧执行，所有状态、effects、顶层导出、变量路径、shape、存储顺序以及 `u` / `p` 向量槽位都保留，因此裁切前后同一次仿真的数值结果一致，差别只在生成代码里少算了哪些东西。它也不做代数化简，只关闭 FlyRuler 自己的依赖切片，NumPy、CasADi、JAX 与 C++ 编译器各自的优化照常进行。

用同一份 IR 分别开、关这个开关，就能看到报告与生成源码的差别：

<<< @/../packages/fly_ruler/examples/core/compile.py#03-compile-5

`model.settings.prune_unused` 是本次编译采用的设置，`model.optimization` 给出只读统计：`enabled` 是切片开关，`entries` 中每项的 `entry`、`total`、`retained` 分别是执行入口及该入口切片前后的表达式根数，`removed_branches` 列出没有被任何入口依赖的完整路径与移除原因。上面片段里，关闭裁切后每个入口的 `retained` 都回到 `total`，`removed_branches` 变空，生成源码中也能看到被恢复的探测支路。源码还包含函数封装与策略报告，字节数不作为实际计算量的判据。

几个容易混淆的点：

- 计数单位是**表达式根**，不是后端指令。警告里的分支数是全局独立死分支数，入口根数是各入口裁切数之和，同一条路径可能跨入口重复计数。
- 只要有一个入口发生裁切，新编译就会发出一条 `RuntimeWarning`；即使 `removed_branches` 为空，也可能存在入口专属裁切。缓存命中时报告仍然可用，但不重复发警告。
- 死分支上出现当前后端不支持的算子不会报错；只有仍然存活的分支才会触发 `BackendCapabilityError`。
- 未被使用的 Jacobian 查询会被一并裁掉，被使用的查询则作为根保留。
- `prune_unused` 参与 program 缓存键与产物元数据，开与关不会共用产物。

## 边界与常见坑

| 现象 | 先查什么 |
| --- | --- |
| 编译报后端不可用 | 该后端没装：JAX 需要 `uv add "fly-ruler[jax]"`，PyTorch 需要 `uv add "fly-ruler[torch]"`，CasADi 随发行包一起装 |
| `cache_policy="readonly"` 下报产物缺失 | 这正是该策略的语义：只复用、不重编；换 `"reuse"` 或 `"rebuild"` |
| 改了声明但结果没变 | 默认 `"reuse"` 按声明内容、编译器设置与后端内容做键；确认改动进了 `System.build()`，或临时用 `"rebuild"` |
| 想知道这次编译复用了什么 | 读 `model.compilation_report.events`，看 `cache_hit` 事件与各阶段耗时 |
| 收到 `FlyRuler pruned ...` 警告 | 至少一个执行入口裁掉了未使用表达式根；全局独立死分支列表可能为空。查 `model.optimization.entries` 的 `total` / `retained` 与 `removed_branches`，警告里的入口根数按入口累加，不是后端指令数量 |
| `compilation_report` 是 `None` | 非 CasADi 的加载模型没有编译过程；CasADi 加载仅恢复 Block 策略事件，不补造耗时 |
| JAX 策略没生效 | `fr.configure_jax_runtime(...)` 是进程级设置；JAX 默认 float32，FlyRuler 不自动开 x64。需要 float64 时，在首次导入 JAX 前显式设置 `enable_x64=True` |
| JAX 与高精度参考有差异 | JAX 默认 float32；转成 NumPy float64 不会恢复已舍入精度。参考要求 float64 时，按误差预算显式启用 x64 |
| 产物目录越积越多 | `artifact_dir` 下按模型与后端分目录；不想要缓存在 spec 里设 `cache_policy="off"` 并指定临时目录 |

## 这一章用到的 API

- [CasADi Block 策略](/api/core/casadi_options)：`CasadiOptions`
- [编译器与编译计划](/api/core/compiler/index)：`Compiler`、`CompilerSpec`
- [编译进度与报告](/api/core/progress)：`CompilationReport`、`CompilationEvent`、`CompilationVerbosity`
- [后端与目标](/api/core/targets)：`targets.numpy`、`targets.casadi`、`targets.jax`、`targets.torch`、`PythonTarget`、`TorchTarget`
- [后端实现](/api/core/backends)：`backends.numpy` 等后端对象
- [编译产物](/api/core/artifacts/index)：`save`、`inspect`、`load` 与 artifact 元数据
- [运行时与模型报告](/api/core/runtime/)：`NumericalSettings`、`OptimizationReport`、`EntryOptimization`、`RemovedBranch`
- [JAX 运行期策略](/api/core/jax_runtime)：`JaxRuntimePolicy`、`configure_jax_runtime`
- 概念页[编译与后端](/guide/concepts/compilation)：缓存策略、产物目录与跨后端差异
