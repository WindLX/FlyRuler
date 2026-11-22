# 后端与代码生成

后端把生成方言与独立的执行 provider 配对。core 内置 NumPy、CasADi、JAX 三条路径，另外提供 native（C++ 编译成扩展）、C++ 工程与 PX4 模块导出。生成协议与执行提供者相互独立，工程导出不经过数值运行实例。

## 协议：三步接入

`codegen/protocols.py` 定义生成协议，`runtime/protocols.py` 定义执行提供者与数组操作；`backends.py` 定义组合两类工厂的 `Backend` 及内置后端：

| 扩展契约 | 方法或字段 | 职责 |
| --- | --- | --- |
| `BackendGenerator` | `emit(program, stage, *, options)` | 只写文件草稿 `ArtifactDraft`，不绑定执行 |
| `BackendRuntime` | `bind(target)`、`runtime_factory()` | 绑定已生成文件并提供数组操作，不持有生成器 |
| `RuntimeOps` | `array`、`zeros`、`flatten`、`reshape`、`slice`、`size`、`concatenate`、`to_numpy` | 扁平向量的打包与解包原语，供 `VariableView` 使用 |
| `Backend` | `create_codegen()`、`runtime_factory()` | 生成期描述：名称、生成器工厂与执行 provider 工厂 |

`Backend` 是 `frozen` dataclass：名字进产物键，所以**改后端名字会换缓存目录**，这是有意的（改了实现就该重建）。自定义后端只要构造一个 `Backend` 实例，再用 `targets.PythonTarget(backend)` 传给编译器即可；`examples/core/extensions.py` 是一份完整实现。

## 内置后端与目标

`backends.py` 把内置后端注册成模块级对象（`backends.numpy`、`backends.jax`、`backends.casadi`），各自的代码生成与运行时工厂是私有函数。

`targets.py` 定义编译目标，与后端分开：

| 目标 | 含义 |
| --- | --- |
| `PythonTarget(backend)` | 用 `BackendGenerator` 生成目标文件：NumPy/JAX 源码、CasADi 函数图或自定义后端文件 |
| `NativeTarget(build_type=..., build=...)` | 生成本机 C++ 扩展并编译成可导入模块 |
| `NativeBatchTarget(batch_size=..., num_threads=..., build_type=..., build=...)` | 生成本机批量扩展，一次推进固定批大小的多份样本 |
| `CppTarget(project_name=...)` | 导出可独立编译的 C++ 工程（CMake） |
| `Px4Target(project_name=..., module_name=...)` | 导出 PX4 外部模块 |

后端负责数学表达式的 lowering；目标决定**产物形态与执行策略**。native/C++ 的 `denormal_mode` 默认 `"inherit"`，显式 `"flush_to_zero"` 在实际执行线程内临时启用 FTZ/DAZ；不改模型表达式。作用域和平台能力见[线程作用域的 subnormal 策略](09-backend-lowering.md#线程作用域的-subnormal-策略)。`compiler.compile(model.program, target=NativeTarget(...))` 从已有模型程序生成 native 目标，再由 `runtime.bind` 绑定运行实例，不必重走声明期。

## 代码生成目录

| 路径 | 职责 |
| --- | --- |
| `artifacts/types.py`、`runtime/bound.py` | 文件草稿 `ArtifactDraft` 与绑定资源 `BoundProgram` 分属不同阶段 |
| `codegen/expressions.py`、`codegen/python/analysis.py` | `_PlanExpressions` 与一次编译的阶段、能力、资源和 SSA 分析 |
| `codegen/capabilities.py` | `validate_backend_capabilities(plan, backend, expressions=...)` 消费共同视图，拒绝不支持的活算子 |
| `codegen/resources.py`、`codegen/python/resources.py` | 类型化资源布局与后端初始化，标准/融合表示共用固定数学数据 |
| `codegen/python/numpy_lowering.py`、`casadi_lowering.py` | 各后端的算子 lower 规则 |
| `codegen/python/generator.py`、`expression_program.py`、`resources.py` | 模块组装、表达式程序与资源固化 |
| `codegen/python/templates/` | 生成模块的模板 |
| `codegen/casadi/blocks.py`、`functions.py`、`units.py`、`native.py`、`project.py` | Block 表示、共享函数图、C 符号与文件计划、native/工程内容生成 |
| `compiler/_native.py` | 工具链探测、CMake configure/build 与本机扩展交付 |
| `_numeric/` | 符号生成与保存源码执行共用的纯数值内核，不依赖 codegen/runtime |
| `runtime/native.py` | `_load_native_functions`：把编译好的扩展加载成运行时函数 |

生成模块返回规范顺序的四元组，CasADi 构图只持有 `_CasadiTraceFunctions` 窄符号接口，不构造 `RuntimeFunctions`。`runtime/python.py` 在绑定时将四元组转换为公开的 `ContinuousResult` / `DiscreteResult`；JAX pytree 与数组身份保持不变。

能力检查先于生成：`BackendCapabilityError` 带着 `.code`、`.backend`、`.operation`、`.path`、`.reason`，能直接指到不支持的算子与路径，而不是等编译报一行 C++ 错误。

## 资源载荷怎么进生成代码

资源值（插值表等）留在 Python 侧：`api/_assets.py` 把大数组外置成 `PayloadRef`，封口声明拥有其 `SourceAssets`；编译时从模型资产显式解析，`_ResourceCatalog` 从活资源解码一次形状与固定布局，`codegen/python/resources.py::_render_resources` 生成各后端初始化与共享轴。通用模块生成器不读取 cubic 特有字段，也不选择资源实现模块。Rust 只接收元数据，所以 FFI 不会传大数组。

## 生成器怎么消费执行切片

Rust 计划里带着八个依赖切片：`full`、`continuous`、`dynamics`、`transition`、`start_transition`、`end_transition`、`constraint`、`observation`。每个切片记录「哪些块、每块要保留哪些表达式根」，以及该块输入端口的路由 `input_routes`；块顺序沿用原有调度顺序，所以裁切只减少计算量，不改变执行语义。

`codegen/expressions.py::_PlanExpressions` 从这些 Rust 切片建立一次共同视图：

- 连续与约束闭包决定保留的 Block、资源和 Jacobian 查询；每个查询的展开表达式也是根。
- 为 continuous、dynamics、constraint、start 与 final 构造阶段变体；final 是步末更新与 observation 的联合闭包。
- 能力检查、资源定位和各阶段 SSA 共享该视图；按 Block/查询作用域内的 `(kind, expr_id)` 遍历 DAG，不展开共享子图。
- `prune_unused=False` 时按完整计划检查和生成；start/final 仍有专用阶段函数。

`_validate_backend_capabilities` 消费 `expressions`，不再独立选择 roots。`_PythonPlanAnalysis` 保存结构分析；每次 Block 渲染返回自己的源码与 initializer，不把单次渲染列表放进可复用分析。死分支的不支持操作不阻断裁切构建，活分支仍带完整路径报错。用户 `call` 的具体 revision、能力与阶数由 `operators/_requirements.py` 在生成和绑定阶段核对。

`_sample_start_fn` 只消费步初更新闭包，`_finalize_fn` 消费步末更新与 observation 的联合闭包，均返回按路径索引的候选。`discrete_fn` 先保留步初候选，再用完整旧离散向量积分，端点求值后合并候选并按统一布局打包；没有阶段间的状态写回。`continuous_fn` 继续即时求值全部更新规则。即使关闭依赖裁切，步初采样与端点最终求值仍分阶段生成专用函数，不调用完整连续函数代替。

`BlockIr.next_step_sample_at` 和 `BlockProgram.next_step_sample_at` 以目标完整路径保存强类型 `SampleAt`，缺省条目为 `End`。声明、规范 IR、缓存身份、压缩计划与保存产物保留阶段。CasADi 从相同生成模块构建离散符号函数，native、批量、C++ 与 PX4 直接导出该函数，因此不依赖 Python wrapper 才能保留时序。

## 数值设置的影响面

- **积分器**：`ModelSettings.integrator` 选择 RK 表（`integrator/_tableau.py` 的 `_ButcherTableau` 与 `_catalog.py` 的只读方法目录），影响连续模型的 `discrete_fn`。
- **依赖切片**：`CompileOptions.prune_unused` 控制 FlyRuler 在生成前按各执行入口裁切表达式根，默认开启且进入 program 缓存键；它不禁止 NumPy、CasADi、JAX 或本机编译器各自的后端优化。消费方式见上面的[生成器怎么消费执行切片](#生成器怎么消费执行切片)。
- **dt**：进产物键，也进 `model.dt`；改 dt 会重建产物。
- **JAX 进程级设置**：平台、预分配与 64 位开关在 `runtime/jax_config.py`（`configure_jax_runtime`），必须在编译前确定——它不进产物键，但会改变生成代码的行为。
- **native 构建参数**：`build_type`、`batch_size`、`num_threads`、`denormal_mode` 及 `NativeBuildOptions` 的生成器、CMake defines、工具链和环境 flags 参与 native 身份；`OperationContext.parallel_jobs`、`build_verbose`、`stream_output` 只影响调度与日志，不参与内容键。

## 缓存的边界

产物按内容键存储在 `OperationContext.store`，取得 plan 后才计算 program 身份；后端名、实现指纹、活用户算子的绑定修订、`dt`、integrator、SO(3) 积分方式、`prune_unused` 及 CasADi Block 配置都是键的一部分。因此：

- 改了 lowering 或模板，要重建（`cache="refresh"`）；
- 换后端名等于换键，旧产物不会误命中；
- 变量布局写入 `layout.json`，生成源码另写入 program artifact 的源码文件，用 `reader = artifacts.open(path)` 查看 `reader.kind`，再用 `info = reader.describe()` 取得设置和目标描述。实际目标类型在 `info.target.target`，Python 目标的后端在 `info.target.backend`。

## 改这一层要注意什么

- **三后端语义一致**：新增算子要同时在 NumPy、CasADi、JAX 路径实现，并在 `codegen/capabilities.py` 登记能力；只做一条路径会让模型在换后端时行为不同。
- **不要在 lowering 里做结构判断**：结构在上一步已检查完，lowering 只翻译。
- **符号路径不做真值分支**：CasADi 的表达式没有真值，JAX 路径要避免数据相关分支与动态 shape。
- **模板与生成物一致**：模板改动后重跑生成，`tests/core/codegen` 会比对行为。

## 验证

| 命令 | 覆盖 |
| --- | --- |
| `just test-python-one tests/core/codegen` | 生成代码在各后端上的行为（`tests/core/codegen`） |
| `just test` | `Backend`、`BackendSpec` 与产物归档 |
| `just _test-rust` | Rust 检查、IR、计划与数值元数据 |

## 深入源码

[后端 lowering 与生成链](09-backend-lowering.md) 从后端 interface 追踪计划、能力检查、生成器与 target 产物。[固定步长积分](18-integrator.md) 说明 RK 系数、方法别名、构造不变量与生成时序。

## 相关页面

- [编译与计划](03-compile-plan.md)：生成前的检查与规划
- [运行时与产物](05-runtime-artifacts.md)：生成物如何被加载
- [扩展 core](06-extending.md)：新增后端与算子的完整清单
