# Backend lowering 与目标分派

本章沿着 `Backend` 的生成协议追踪表达式如何成为可调用 Python、native 扩展或可交付工程，并说明能力检查和缓存身份的边界；用户侧目标选择见[代码生成教程](../../../guide/components/core/05-codegen.md)。

## 源码阅读表

| 源码（相对 `packages/fly_ruler`） | 阅读重点 |
| --- | --- |
| `python/fly_ruler_core/backend_spec.py`、`backends.py`、`targets.py` | `BackendGenerator`、`RuntimeOps`、`Backend` 的配对关系与 target 类型 |
| `python/fly_ruler_core/compiler/compiler.py` | `Compiler.compile` 与 `convert` 对目标的穷举分派 |
| `python/fly_ruler_core/codegen/expressions.py`、`codegen/python/analysis.py`、`codegen/capabilities.py` | 共同活根、阶段变体、一次编译内的分析复用与能力验证 |
| `python/fly_ruler_core/codegen/resources.py`、`codegen/python/resources.py` | 类型化资源布局与后端资源初始化 |
| `python/fly_ruler_core/codegen/python/generator.py`、`numpy_lowering.py`、`casadi_lowering.py` | 计划调度与表达式方言转换的分界 |
| `python/fly_ruler_core/codegen/casadi/blocks.py` | Block 策略、最小依赖、阶段共享与局部函数初始化 |
| `python/fly_ruler_core/codegen/casadi/functions.py`、`persistence.py` | 数学图构建与数值适配、函数图持久化 |
| `python/fly_ruler_core/codegen/casadi/units.py`、`native.py`、`project.py` | C 符号/文件计划、native 构建、C++ 与 PX4 工程生成 |
| `python/fly_ruler_core/codegen/python/templates/`、`codegen/casadi/templates/` | 生成模块、CMake、Python wrapper、PX4 文件的实际产物形状 |
| `python/fly_ruler_core/artifacts/store.py` | system、plan、program 键及发布依赖 |

## 调用链：计划到目标

```mermaid
flowchart LR
  A[SystemIR] --> B[Compiler.compile]
  B --> C[Rust CompiledPlan]
  C --> D{target}
  D -->|PythonTarget / TorchTarget| E[能力检查与 lowering]
  E --> F[BackendProgram]
  D -->|NativeTarget / NativeBatchTarget| G[CasADi 函数]
  G --> H[生成 C + wrapper + CMake]
  D -->|CppTarget / Px4Target| I[CasADi 工程模板]
```

`Backend` 把惰性 `codegen_factory` 和 `runtime_factory` 绑在同一名称下：前者解释 plan 表达式，后者为 `VariableView` 提供构造、reshape、切片、拼接和显式 `to_numpy`。这样生成器输出的数组方言与运行时打包规则不会错配；缺少可选依赖时的 `MissingBackend` 会报安装错误，不自动改用其他数组库。

`Compiler.compile` 先按目标类型进入 Python、Torch、native 标量、native batch 或工程导出分支。Python target 用其 `Backend` 生成并恢复运行模块；内置 `targets.numpy/jax/casadi` 是内置后端的简写目标。`TorchTarget(device, dtype)` 走同一条 Rust 计划与 Python 生成器，只是把表达式 lower 成 eager 的 `torch` 方言：设备与精度作为模块级常量写进生成源码并进入 program 内容键，因此同一进程可以同时持有 CPU/float32 与 CUDA/float64 的模型，加载产物时 device/dtype 必须与保存时一致。生成器额外导出无零时长分支的 `_flow_nonzero` 函数，供批量视图按样本映射。Native 路径以 CasADi 函数为共同中间层，随后导出 C 并构建 Python 扩展；`CppTarget` 和 `Px4Target` 则生成工程文件，不返回可直接调用的 `CompiledModel`。`Compiler.convert` 接受 CasADi 模型转为 native 目标，复用其计划和函数语义，因此无需重新声明系统。

## Lowering 前的能力契约

`validate_backend_capabilities` 在渲染前确认操作在所选方言中有经过声明的语义。它维护显式 operation 集合及按 backend 列出的不支持原因；遇到 Rust 新增而尚未登记能力语义的 operation 同样失败，避免误把缺少语义当作漏写某个 NumPy/CasADi 调用。错误带 backend、operation、模型路径和原因，便于从表达式根定位。

`PlanExpressions` 一次读取 Block 程序，以 Rust 执行切片选择连续、约束、动力学、start 与 final 阶段根，同时保留 Jacobian 查询的展开表达式。启用 `prune_unused` 时只选择活根；关闭时保留完整计划。能力检查、资源定位与阶段 SSA 消费同一视图，故死分支上不支持的算子不会阻断裁切构建，活分支仍会失败。遍历按 Block/查询作用域内的 `(kind, expr_id)` 去重，Signal 包装和内部 Expr 分别访问，不跨作用域误合并。NumPy 没有系统级 Jacobian 自动微分支持；CasADi 的 SX 对若干索引、round、stop-gradient 等操作也有明确限制，详见 `capabilities.py`，不要依据 API 名称猜测语义。Torch 后端支持 Jacobian 查询，生成的 Jacobian 表达式保持可微，外层还能继续用 `torch.func.jacrev` 或 `torch.autograd.grad` 叠加求导。

## 方言 lowering 与结构生成

Python generator 负责变量解包、block phase 调度、系统函数、积分入口及模板上下文；表达式 lowering 负责把单个计划节点拼为 `np`、`jnp` 或 `ca` 表达式。结构问题（块次序、布局、入口根）应查 generator 和模板；算子值及导数语义应查对应 lowering 和能力矩阵。模板生成的模块同时携带资源初始化、向量 pack/unpack 和连续/离散/约束函数。

`codegen/casadi/functions.py` 从同一计划构造 continuous、constrain、discrete、flow 函数。Native 生成器先从同一 plan 将 cubic 降低为模板融合节点，保留其他算子的原图，再通过公共 C 发射计划生成 `units/*.c` 与单文件汇总入口 `combined.c`，创建 `model_info.json`、pybind11 `wrapper.cpp` 和 `CMakeLists.txt`，然后编译成由 `native_module_name` 确定名称的扩展。batch target 把固定 `batch_size`、线程数与构建类型注入 wrapper 和工程参数。独立 C++ target 走 `codegen/casadi/project.py` 的 CMake 工程模板；PX4 target 走 module 模板并采用 PX4 外部模块布局，这两者的构建入口与依赖不同于 Python runtime。

## 编译分析与资源的生命周期

`_PythonPlanAnalysis` 拥有共同表达式视图、能力集合、`ResourceCatalog`、`MatrixAnalysis`、阶段 SSA 程序和 CasADi Block 编译决策。`BackendProgram` 与编译后的 inspection 可以在本次进程中持有这份私有分析，以便从 canonical 图生成 fused C 图时复用；`RuntimeFunctions` 和 `CasadiFunctionSet` 只承载执行函数，不携带编译上下文。归档不保存这些分析对象，恢复后需要 C 冷构建时才按 plan 重建。

`ResourceCatalog` 只解析所选活资源，把持久化字段变成矩阵资源 `MatrixResource`、基础节点表 `InterpolationResource` 或带局部基函数的 `CubicResource`。网格形状、通道数、cubic 局部基函数和共享轴几何身份只准备一次，canonical 与 fused 渲染共用。大表仍保留 payload 引用，不先转成 Python 列表再丢弃。`codegen/python/resources.py::render_resources` 负责数组方言、共享轴函数及 symbolic/fused 构造器选择；渲染结果 `ResourceCode` 显式包含初始化源码和它声明的共享轴函数名，不修改 lowerer 状态；生成器绑定这些结果，不解释 cubic 字段或后端模块路径。声明与持久化格式不变，恢复不重新拟合。

预算按实际 DAG 节点身份计数，SSA 按表达式语义消重，Block 策略按阶段执行成本决策；三者回答不同问题，不能用一个全局节点集合替代。

## 逻辑矩阵与紧凑存储

`fr.math.matrix` 只转发到 `api/matrices.py::declare_matrix`。这一层保留符号、Bool 和作用域外表达式的原有契约；作用域内实数常量与矩阵表共用 `_PreparedMatrix`：先确定逻辑 shape 与系数布局，再登记资源。`prepare_interpolator` 统一校验网格并准备插值，不在两个声明入口各写一套查表校验。静态资源登记为 `ResourceKind::Matrix`，Rust 的输出维度为 `Dimension::Matrix(m,n)`。资源持久化逻辑 shape、可选 CSR 结构和紧凑系数来源；`ResourceCatalog` 解码为 `MatrixResource`，其插值部分仍是既有 `InterpolationResource/CubicResource`。常量与表不新增平行查表算法，也不把长度 `nnz` 的 Signal 假装成二维矩阵。矩阵输入/端口维持原数组 ABI。

对表值 $V$，静态结构为 $S_{ij}=\bigvee_{k\in\text{grid}}(V_{kij}\ne0)$；只归并网格轴，不归并矩阵轴，不做阈值近似。每个可能非零位置形成一个插值通道，查询、系数过零和状态链式项仍参与原生 AD。未知符号项和参数默认值不用于证明恒零；现有完整矩阵表达继续有效。

`analyze_plan` 从一次解码的 `ResourceCatalog` 建立 `MatrixAnalysis`。`matrix_view` 迭代跟踪局部资源/转置链，并按表达式身份缓存结果，能力检查和 lowering 共同消费同一份 shape 与视图，不再分别扫描原始资源或重复递归展开。物理端口仍是普通数组边界，不从端口的编写期表达式推断稀疏存储。NumPy/JAX/Torch 的 SSA 降低使用紧凑系数表示，并在乘法处消费静态行列索引，结果/端口需要矩阵时才物化普通二维数组。转置只改变索引视图，不在每步重排系数。JAX 用 gather、乘法与 scatter-add，未引入实验性 sparse 类型；多右端项按整批列计算，不对 nnz 做 Python 标量循环。能力检查拒绝未覆盖的稀疏代数，而非在 lowering 中静默稠密化。

CasADi 的资源初始化将全部静态节点/样条系数按 CSC 通道一次预排，直接构造原生稀疏 MX，乘法/转置使用后端矩阵运算。稀疏结构是矩阵资源内部的 `MatrixSparsity`，不另建独立资源种类、句柄或稀疏乘法算子。资源存储、实现指纹、源生成和恢复仍走同一 artifact 链，新进程从模型资源重建，不能依赖上一次编译进程的矩阵缓存。

`PyResource` 的输入坐标数来自声明元数据，保存为确定的 `usize`；常量矩阵为零坐标。`resource_call` 的 Rust 元数据推断逐轴核对标量形状，因此从 Python 声明或持久化 IR 进入的非标量坐标都会在后端生成之前拒绝，NumPy/JAX/Torch 不再静默取第一项。

## 多线性资源的导数图

CasADi 的 `linear` 资源在 `codegen/casadi/resources.py` 构图；一维直接读取原节点多通道插值，多维继续使用显式轴权重乘积。Python 模板只传入网格和各输出通道的 Fortran 序列。SX 函数、MX 视图及 native/C++ 生成共享该图。各轴的一维线性插值把物理坐标 $z_j$ 映射到分数节点坐标 $q_j$：内部节点恰好映射到整数，表外继续线性外推。选择下胞索引 $i_j=\min(\max(\lfloor q_j\rfloor,0),N_j-2)$，令 $s_j=q_j-i_j$，胞内表达式为：

$$
F(z)=\sum_{\epsilon\in\{0,1\}^n}V_{i+\epsilon}\prod_{j=1}^n s_j^{\epsilon_j}(1-s_j)^{1-\epsilon_j}.
$$

索引选择的 AD 为零，坐标的一维插值在开胞内的二阶导数也确实为零。跨轴混合导数由显式权重乘积产生。不要把整张多维表替换回默认 `linear` 插值器再依赖其高阶 AD：一阶值正确不能推出导数图可继续求导。

常量只保存原节点，以网格的 Fortran 顺序排列节点、节点内交错输出通道。运行时由各轴索引计算节点基址，读取当前胞的 $2^D$ 个节点向量，再做显式权重乘加。内部节点使用右胞，最外侧节点及表外使用端胞。读取索引由 `floor` 截断导数，混合项仍来自权重；不使用会截断高阶 AD 的独立导数表。

CasADi 以 `never_inline` 的 MX Function 保留向量和局部读取，通道乘加生成循环，不为每个输出创建 SX 标量加权式。存储是 $M\prod_j N_j$ 个表值，不再预打包 $M2^D\prod_j(N_j-1)$ 个角点。模块源码也只读取一次表 payload，不为每个通道生成一个加载表达式。构图模块参与 program 指纹；恢复旧序列化图不会采用新表示，应从声明重编译。NumPy、JAX 和 PyTorch 在各自模板中按角点权重求值。JAX 与 PyTorch 保留胞内混合导数；native 执行生成的数值与导数图，没有独立的运行期 AD 接口。一致性回归应覆盖表值、第一阶控制效能、外层混合 AD、节点单侧、外推与生成 C 的导数求值。

## MX 系统图与共享积分

系统追踪使用 MX 符号，字面常量和零张量使用 DM，避免把 SX 与 MX 混入同一算式。已有小型 SX 叶函数仍可通过 Function 调用嵌入，SX 调用方也可穿过 MX Function 继续求导；没有强制 `expand()`。矩阵乘法按 $AB=(B^T A^T)^T$ 降低，使输入/参数的行主序 reshape 与转置相消，直接读取原扁平向量；输出仍按原 ABI 打包。56×544 样本的 C 工作区由约 30,576 个数降为 57 个数，避免每次复制整张参数矩阵。系统级 Jacobian 查询使用同一 MX 追踪域，SO3 切空间映射和行主序公开 ABI 保留。`solve` 与 `inv` 按静态矩阵/RHS 形状共享一个 MX QR 求解叶函数；该叶函数保留调用，因为默认 MX QR 没有 `eval_sx`。这样 SX 调用方仍可求 Jacobian/HVP，生成 C 和序列化使用同一求解图；`inv` 通过求解单位矩阵实现，不改为另一套数值公式。

生成模块提供独立的 dynamics dependency slice。CasADi 将其构造为一个 `dynamics_fn`，将约束构造为 `constrain_fn`，再把两者作为函数依赖传入原有 tableau 装配。RK4 的四个 stage 各调用同一 RHS，但输入是各自的绝对时间和阶段状态。RHS 不消费观测切片，也不缓存上次状态结果；全量参数向量作为原有 ABI 输入传递，不在每次阶段重新按路径打包。

`flow_integrated(t,x,xd,u,p,h)` 只有一份积分函数体；`flow_fn` 用真正的 MX switch 在 $h=0$ 时返回未经投影的 $x$，不计算 RHS 或约束。`discrete_fn` 调用同一 `flow_fn(...,dt)`，然后按原规则合并步初与步末采样。端点输出仍在离散历史提交前、使用旧 `xd` 计算。函数调用结构随 CasADi 序列化和 C/native 发射保存，不只是在 Python helper 层复用。函数持久化由 `codegen/casadi/persistence.py` 统一负责：四个入口由同一个 `StringSerializer` 编码为标准 CasADi 向量流，显式写完临时文件后替换 `function_graph.casadi`，不依靠析构触发刷盘。`FileDeserializer` 恢复共同依赖的对象身份；缓存命中与 bundle 加载不再执行生成源码或重建局部内核。原来的单入口文件仍按原签名保存，既有 artifact 文件校验覆盖 `CASADI_FUNCTION_GRAPH` 角色。

资源、RHS、积分体与零时长 switch 保留调用边界；最外层四输出装配不强制 `never_inline`，让 SX 调用方消除未消费的输出。否则，对某个输出求高阶导数时可能连带生成其他观测 Jacobian 的导数，显著扩大 C 函数。

MX 的目的在于保留张量与可微函数边界，降低构图及 C 编译规模；它不自动保证每个小算子的执行更快。性能复现入口是 `packages/fly_ruler/benchmarks/compilation/hybrid.py`，分别报告声明、符号构图、native 冷构建、最大 C 函数、主进程/最大子进程 RSS 与预热后 100 次运行原始系列。保持 Release/O3，不启用 fast-math。

## Block 的确定性 SX/MX 策略

`CompilerSpec.casadi` 保存不可变 `CasadiOptions`，覆盖映射在构造时复制；`codegen/casadi/blocks.py` 的 `BlockCompilation` 先用原声明 IR 的 Block 集合验证精确路径，再消费实际依赖切片的局部 SSA。它拥有表示与内联策略、最小依赖绑定、阶段函数共享和初始化名称；通用 generator 只提供带类型的 `BlockVariant` / `BlockPhase`，不再组装 CasADi 专属上下文字典。`Analysis.casadi` 持有这一编译计划，`BlockDecision` 对同一 Block 只决策一次，canonical 与 fused 构图复用决策；各 phase 仍独立计算，不能把观测重新带入 RK 动力学。

策略顺序是精确覆盖、强制默认模式、auto 保护集合、已知 SX/成本能力、标量预算。保护集合包含全部 matmul、求解、稀疏乘积、插值和嵌套系统导数。auto 不识别运行参数默认值，也不做计时试编。当前策略版本为 1、内部预算为 1024。每个实际生成阶段内部按 SSA 的语义 CSE 去重，再累加阶段成本；同一表达式跨两个实际阶段执行时计两次。逐元素运算按输出元素数计，归约按参与元素的合并次数计（mean 另计除法）；静态索引、reshape、transpose 与拼接不计算术。未知成本或未声明 SX 能力使用 MX。自定义 `call` 没有独立 SX 生成声明，auto 为 MX、强制 SX 明确失败；原 provider 能力和最高 AD 阶数继续审核。

Block 编译 module 为每个阶段建立 SXFunction 或 MXFunction，只传该阶段实际读取的状态、输入、参数和时间。同一 Block 内，若两个阶段的降低程序、结果顺序与实际依赖端口完全相同，则复用一个函数体；不跨 Block 合并。每次调用仍传入当前阶段参数，这不是运行结果缓存。矩阵依赖以行主序扁平参数传递，函数内部恢复逻辑 shape，调用端与 matmul 的转置相消。Block 函数的表示选择不等于强制保留调用：装配时内联 MX Block 和极小 SX Block 表达式，较大的 SX Block 保留默认调用（不强制 never_inline），避免 MX 依赖函数为输入保守分配整张大参数矩阵的中间工作区；MX 矩阵原语仍是矩阵原语，资源、求解器和共享 RHS/积分边界继续保留。小 SX 函数不被统一设为 never_inline，高阶 AD 可以删除未消费输出。

每次渲染返回自己的 `RenderedBlock(source, initializers)`，初始化列表不存进可复用的 Block 分析；只保留表示和阶段程序的结构缓存。生成模块只暴露一个 `_initialize_casadi_blocks()` 初始化入口；运行适配器在绑定用户算子后调用它，统一构造函数映射，不再用跨模板的 initializer 列表约定。QR 求解叶的初始化源码由 lowerer 显式提供，`imports` 仅声明导入。

规范配置（覆盖键排序）与策略版本进入 CasADi program 内容键；内部用不可变 `BlockDecision` 元组传递最终决策，只在生成源码、manifest 和报告处转换为字段记录，读取时由 `restore_block_decisions` 统一还原。恢复不重新猜测模式。`model.sx/model.mx` 决定外部符号变量和打包，内部 MX 主图与局部表示是独立维度。

## C 符号计划与独立编译单元

`codegen/casadi/units.py` 是 native、C++ 和 PX4 的共同发射边界。CasADi `CodeGenerator` 先消费完整函数集合一次，保留其全图函数/常量去重；随后用 Tree-sitter C AST 建立文件作用域的定义、类型声明、函数调用与数据引用。大型数值初始化只保留不透明 payload：CodeGenerator 保留的数值/稀疏数据由其生产契约识别，其他常量逐 token 检查；解析视图保持字节偏移，实际输出仍使用原始值，不为数百万常量创建 AST 或正则回溯栈。分析结果先组成 `_CProgram`（声明、定义、引用及工作区），再由纯内存规划产生 `CSourcePlan` 与带类型的 `CSourceFile` 唯一归属；最后一次 `write(directory)` 写出头文件、源码、JSON 和归档。分析与物理分配不访问文件系统，native、C++ 和 PX4 仍只消费 `emit_c_units` 返回的 `CompilationUnitPlan`。共同头文件显式提供跨单元函数声明和只读数据的 `extern` 声明。函数体和浮点字面量按原 AST 范围保留，不按正则或行号截断函数，也不为每个顶层入口重新调用 CodeGenerator。

物理清单包含 `model_api.c`、各 `kernel_N.c`，以及实际需要的数据/辅助文件。大于 64 KiB 源文本的单个常量数组独立放入 `data_<symbol>.c`，小型数据合并到 `data.c`；不把一个大数组重复到各计算单元。小型无局部静态状态的 CasADi 辅助函数放在内部头文件作 `static inline`，避免每次小矩阵/复制调用跨文件跳转。它们和表数据不是同一种共享策略。

融合 cubic 模板用保留给编译器的 `flyruler:shared-readonly` 标记声明系数数组地址不可观察。该 pass 核对 `static const`、完整类型/维度与数值字面值，在 AST 作用域内显式重绑到唯一全局只读符号，使值、gradient 和 HVP 共用一份系数表。匹配不做浮点近似；未标记的 provider 局部静态对象不合并，不改变其地址和状态语义。普通 CasADi DM 常量仍由 CodeGenerator 的已有去重处理。

`with_mem=True, force_canonical=True` 保持原 `casadi/mem.h` 描述表与 canonical sparsity ABI。工作区尺寸从生成头文件的 `*_SZ_ARG/RES/IW/W` 读取，C++ wrapper 不再把解释器 `Function.sz_w()` 当作实际 C 工作区；native wrapper 继续读取 `*_work`。计算函数的 `arg/res/iw/w/mem` 显式传递，各模型、线程和 batch 样本拥有原来的可变工作区，只读表共享。AD 在完整 CasADi 数学图上先完成，物理单位计划不承担第二套导数实现。

`templates/c_units/model_internal.h.jinja2` 与 `combined.c.jinja2` 只规定 include guard、声明位置和汇总入口的固定文本。AST 绑定、内联判定和文件归属仍在 Python 计划中完成；函数体、大表与浮点字面量直接写入物理单元，不经过模板重排。`units/plan.json` 继续用 JSON 编码，归档继续用 ZIP；发行验收按源码中的模板路径清单核对 wheel/sdist，不维护固定模板数量。

`units/plan.json` 只记录符号、源文件、依赖和实际 C 工作区，不声明 LTO 是否启用；IPO 是 CMake 工具链设置，实际命令以构建日志为准。

CMake 只编译计划中的单位，不编译汇总 `combined.c`；native 将 C++ wrapper 排在源码清单前部，使它能与独立 C 内核并行，而不是等所有 C 单元结束才编译。native 使用 pybind11 `NO_EXTRAS`，默认关闭跨单元 IPO；显式用户 CMake 设置仍由原配置接口传递。独立 C++ 工程在未指定单配置构建类型时默认 Release；PX4 使用外部工程工具链。源码单位和计划使用 ZIP_STORED（只打包，不在冷路径压缩大表），通过 `GENERATED_C_UNITS` 归档进现有 manifest 的文件校验，工程缓存恢复从该归档重建单位树，无插件扫描或新增哈希门禁。原 `combined.h`、路径布局、native ABI 和二进制加载入口保持不变。

分单元不拆开一个巨大算术函数，因此先用 Block 策略和结构化资源控制函数规模，再利用独立 C 单元并行构建。可复现的并发基准为 `benchmarks/compilation/units.py`：同一份合成八 Block 源码按 1/2/2/1/1/2 任务顺序交错重编译，记录墙钟和各进程 high-water RSS，不设置资源限制。

## 紧凑矩阵乘积的导数

矩阵资源保存逻辑 shape、内部行索引与紧凑系数；模型只声明矩阵、矩阵表和普通乘法。结构提取、后端布局及载荷外置由编译器负责，不要求作者维护索引或通道顺序。CasADi 在初始化时将静态表预排为 CSC，NumPy/JAX/Torch 绑定静态行列索引；每次只处理查询、系数和右端项，不在执行时扫描矩阵或转换存储格式。

对模式中的项 $e=(r,c)$：

$$
\dot y_r += \dot v_e x_c + v_e\dot x_c,\qquad
\bar v_e=\bar y_r x_c,\qquad
\bar x_c +=v_e\bar y_r.
$$

这些规则由后端对相同表达式自动求导，因此 HVP 仍包含系数与向量的交叉项。若 $v=T(q)$，则 $\dot y=M(v)\dot x+M(T'(q)\dot q)x$；$q=q(x)$ 时还有对应链式项，不能把调度查询冻结。插值与乘积可直接以 MX 函数组合，生成局部读取、通道循环和稀疏乘积循环；当前不增加第二套手写融合 native 内核或独立 AD 规则。

结构未保存的位置恒为零，显式保存但运行时系数为零的位置仍可求导。不阈值删除小项；只有所有节点完全相同的系数才可能作精确常量提取，当前通用实现不做近似压缩。

## 合成规模测量

2026-10-16 的复现使用 Linux x86_64、CPU float64、GCC 16、四核亲和性、两任务 CMake build，保持 Release/O3，无 fast-math。基线是 PyPI 0.1.3（原 pybind11 extras），候选使用默认 auto Block 策略与多编译单元，默认关闭 IPO；每个对照分别运行三个新进程，表内取中位数。该系列采用 `cache_policy="off"`，冷 compile 不含 artifact 的持久化发布；这些数据衡量结构化图与分单元实现，不是后续内部 module 重构的重新测量。运行时间是在五次预热后的一百次调用中取中位数，再对三个进程取中位数。最终候选的各次计时串行进行，本会话未同时运行验证；机器没有独占条件，旧基线与中间候选的主机负载也未严格控制。

| 指标 | 56×544 动态参数矩阵：原实现 → MX | 26 节点×4,096 输出线性表：原实现 → 紧凑 MX |
| --- | --: | --: |
| 符号 compile | 0.149 → 0.058 秒 | 0.237 → 0.049 秒 |
| native 构建 | 19.19 → 4.03 秒 | 21.44 → 4.17 秒 |
| 冷 compile 合计（不含声明） | 19.34 → 4.09 秒 | 21.67 → 4.22 秒 |
| 基准 Python 进程峰值 RSS | 188.8 → 121.1 MiB | 161.8 → 126.3 MiB |
| 最大构建子进程峰值 RSS | 1,085 → 432 MiB | 866 → 432 MiB |
| 最大 C 函数 | 91,985 → 53 行 | 25,278 → 103 行 |
| 原节点表 / 派生读取表数字数 | 无固定矩阵系数表 | 106,496 / 204,800 → 106,496 / 106,496 |
| native 稳态求值 | 13.46 → 13.94 微秒 | 10.29 → 9.16 微秒 |

RSS 分别是单个进程的 high-water mark，不是同时占用内存的总和；构建子进程包含 C 与 C++ wrapper。C 文件统计导出的四个符号函数，文件大小包含常量初始化文本，单个函数行数不包含这些表。矩阵样本的稳态求值接近基线；保留行主序布局消除了直接 MX 乘法版本每次转置整张参数矩阵的代价，该中间版本的 24.67 微秒原始系列也保留在数据文件中。

auto 策略接入前，32,768 输出的紧凑 MX 线性表单次冷 compile 为 5.01 秒，保存原节点 851,968 个数，最大函数 103 行、最大构建子进程约 370 MiB；稳态约 67.04 微秒。同尺寸旧基线的 C 编译在 693 秒时主动结束，记录为未完成观测，其 C 为 52.37 MB、最大函数 202,089 行，不将该下界当作完整编译耗时或固定加速倍数。

静态 680×680、每行 48 项的合成稀疏调度样本保存 32,640 个动态系数及 26×32,640 个原节点值；三进程冷 compile 中位数为 5.31 秒，最大函数 110 行、Python 峰值约 254 MiB、最大构建子进程约 432 MiB，native 稳态约 78.21 微秒。输入表按脚本公式合成，不需要飞机数据。原始时间系列、存储及 RSS 在 `packages/fly_ruler/benchmarks/compilation/2026-10-16-hybrid.json`，对应统一矩阵入口接入前的实现。同目录 `hybrid.py` 的现行稀疏样本使用 `matrix_table`，不将历史数值移作新入口的实测结果。

### 分单元构建的收益与开销

同一份八 Block、每块 384 元素的 SX 合成源码有 14 个 C 编译单元，最大单元约 61 KiB。按 1/2/2/1/1/2 任务顺序交错清理重编译，每种并发度各三次：单任务中位 15.04 秒、双任务 7.75 秒，最大构建子进程约 432 MiB。这个对照隔离的是同一份源码的构建并发，不代表完整飞机的加速倍率。

分单元不是每个模型都更快。加入 C 计划前的 auto 候选，矩阵、4,096 输出表、稀疏调度样本冷 compile 分别为 3.96、3.80、4.59 秒；当前为 4.09、4.22、5.31 秒。小图的独立 C 编译、符号计划及源码归档会增加成本，关闭 pybind11 的自动 LTO 后，wrapper 编译子进程峰值也从约 370 MiB 增至 432 MiB。主要的大幅下降来自前面的结构化数学图；C 单元提供的是大模型的可并行构建与单份依赖归属。

最终候选的 native 增量阶段如下，单位为秒、各列分别取三次中位数；这是父阶段的细分，不应再与冷 compile 合计相加：

| native 阶段              | 动态矩阵 | 4,096 输出表 | 稀疏调度 |
| ------------------------ | -------: | -----------: | -------: |
| C 发射、AST 计划与归档   |    0.018 |        0.140 |    1.035 |
| wrapper / CMake 源码生成 |    0.003 |        0.003 |    0.003 |
| CMake configure          |    0.536 |        0.537 |    0.536 |
| C/C++ 编译与链接         |    3.446 |        3.465 |    3.476 |

大型数值表按不透明 payload 处理，避免 AST 按数值个数膨胀。完整测量系列与单/双任务构建系列保存在同一 JSON 中。复现并发对照使用 `benchmarks/compilation/units.py`，不设置系统内存限制。

## 张量积 C² cubic 表示

后端无关的 `codegen/resources.py` 负责节点/输出布局校验与 payload 装配，在资源声明时用 SciPy `make_interp_spline(..., k=3, bc_type="not-a-knot")` 逐轴解带状插值系统。令一维配点矩阵 $A_d[j,i]=B_{i,3}(x_{d,j})$，各轴依次解 $A_d c=y$，等价于张量积系统但不显式构造 Kronecker 矩阵。输出通道作为右端的尾部轴保留，系数张量与原表具有相同形状。

$$
S(z)=\sum_{i_1,\ldots,i_D}c_{i_1\ldots i_D}\prod_{d=1}^D B_{i_d,3}(z_d).
$$

一轴的 clamped knot 向量为 $[x_0,x_0,x_0,x_0,x_2,\ldots,x_{n-3},x_{n-1},x_{n-1},x_{n-1},x_{n-1}]$；四节点时只保留两端各四次。原网格点与样条结点是不同概念：not-a-knot 省去 $x_1,x_{n-2}$ 处的拼接。这些原网格面仍可作为连续性检查位置。

每个非退化 knot span 只有四个活跃基函数。准备阶段用 BasisFuns 的多项式递推产生这四个基函数在局部坐标 $u=(z-\ell)/h$ 下的升幂系数，每轴每 span 保存 $4\times4$ 个数；不展开每个多维胞的 $4^D$ 个幂系数。运行时读取 $4^D$ 个局部系数向量，以 Horner 计算基函数，再沿各轴收缩。存储规模为 $O(M\prod_d n_d+16\sum_d n_d)$，求值算术规模与 $M4^D$ 相关，定位使用各轴跨度边界。

$$
B_{i,p}(z)=\frac{z-t_i}{t_{i+p}-t_i}B_{i,p-1}(z)+\frac{t_{i+p+1}-z}{t_{i+p+1}-t_{i+1}}B_{i+1,p-1}(z).
$$

每个内部 knot 为单结点，三次 B-spline 具有 C² 拼接；张量积的同轴二阶及跨轴混合导数由同一表达式产生。局部索引的导数为零不意味着基函数权重的导数为零，局部坐标的 $1/h$ 因子必须保留。表外仅选择首末 span，仍以原查询坐标计算 $u$，从而延拓首末多项式；没有 query clip、零值或零导数支路。

CasADi 在构图时沿最短轴预打包重叠的四点窗口，保持剩余轴的 Fortran 顺序和窗口内通道交错。原轴长度为 $n_{\min}$ 时，派生常量存储相对原系数的倍率为 $4(n_{\min}-3)/n_{\min}<4$；四节点轴无额外系数存储，公开 payload 仍保存原紧凑张量。每个窗口读取四个支撑点的全部输出，`map` 调用数从 $4^D$ 降至 $4^{D-1}$，运行时读取规模仍是局部 $M4^D$，不会复制整张一维表或展开所有多维胞。单 span 轴的 CasADi 定位及基函数元数据读取直接成为常量。构图保留内部 MX 函数，以 `never_inline=True` 支持 SX/MX 调用。查询坐标维度远小于常量系数数目，`ad_weight=0` 选择 forward AD；函数边界使 MX AD 先消除整数索引的零种子，再生成数值导数。提前展开为 SX 会为每个系数读取保留零方向的 forward 调用，高阶 AD 又复制这些读取，形成额外图规模与运行成本。保留 MX 并不改变多项式或引入独立拟合的导数表，生成 C 仍包含全部依赖，无运行期 CasADi 插件需求。

整数读取保留默认 AD 设置。CasADi 3.8.1 的 `is_diff_in=False` 和 `stop_diff(..., 1)` 在 SX 嵌套 AD 探针下会产生 NaN；这里不使用这些选项或 `custom_jacobian`。模板传入持久化系数，不调用独立 bspline 拟合插件，其默认表外零值不符合端片延拓合同。Torch 用逐轴乘加归约。

JAX 的 `codegen/jax/resources.py` adapter 封装局部读取、基函数与求导，模板仅传入统一 payload；其他后端不导入 JAX。`dynamic_slice` 连续读取形状为 `(4, ..., 4, M)` 的局部块，各轴 start 已由 span 选择限制在 `[0,n_d-4]`，因此切片操作的自身边界限制不会裁切查询坐标或改变端片延拓。普通 `jacfwd` 会沿 tangent 维度传播张量，解析 `custom_jvp` 则复用已收缩的末轴前缀，分别用一轴的导数权重替换原权重形成梯度列，最后与坐标方向相乘：

$$
\frac{dB}{dz}=\frac{(3p_3u+2p_2)u+p_1}{h},\qquad
\dot S=\sum_d\left(\partial_d S\right)\dot z_d.
$$

CPU 的解析规则另外对值与梯度组成的 jet 定义 JVP，复用收缩前缀 $T$ 和它的方向导数 $\dot T$。以 $C_d(T,b_d)$ 表示沿轴 $d$ 的收缩，有：

$$
T_{\mathrm{next}}=C_d(T,b_d),\qquad
\dot T_{\mathrm{next}}=C_d(\dot T,b_d)+C_d(T,b'_d\dot z_d).
$$

梯度列的方向导数以同一递推替换 $b_d$ 为 $b'_d$，并加入 $b''_d\dot z_d$ 项，直接得到 $H\dot z$，不形成完整 $M\times D\times D$ Hessian。CPU 对四节点轴静态消除定位；GPU 保留原紧凑一阶规则和定位表达式，避免改变小负载的融合及分派。设备策略在固定系数构图时由其实际放置决定；性能测量应在构图前设置目标设备，跨设备执行不改变数学契约。

该 JVP 是可微多项式表达式，不停止梯度、不保存独立导数表，也没有固定求导阶数。外层 JVP/VJP 与 Hessian 继续对这些表达式求导；公开系统回归覆盖混合项、节点两侧和表外。值、偏导收缩和最终方向乘法均使用 `precision=HIGHEST`，它不把 FP32 运算变成 FP64，也不保证与另一归约顺序逐位相同。

共享准备以节点及基函数字节的 SHA-256 识别几何，另以 Block phase 内的坐标 SSA 引用决定是否复用。CasADi 每轴返回一个 index 和四个权重，消费函数沿最短轴读取系数并收缩；消费函数内部再次保留 `floor(index)`，让它自己的 AD 消除索引方向，而不是在不透明函数边界内计算最后乘零的读取导数。连续函数、离散函数和 flow 的 cubic 图启用公共表达式消重，使相同纯调用也能跨块合并。每次 RHS 使用当前坐标，没有运行期查询缓存；RK4 的变化坐标形成不同表达式。JAX 复用不可变的几何数组对象，使相同轴在 trace 中只有一份捕获常量身份；两个二维表由十份常量降为六份（两张系数表与两组几何数据），给 XLA 提供识别重复计算的共同输入。单纯复用数组不等于所有后端或设备获得相同的性能倍率。

C/native 的融合内核使用连续输出通道布局，局部系数读取后逐轴收缩。令 $T$ 为当前值前缀，$G_a$ 为已经处理轴的梯度前缀，$\dot T$ 为方向导数，$V_a$ 为梯度的方向导数，处理轴 $d$ 时有：

$$
\begin{aligned}
T^+ &= C_d(T,b_d), & G_d^+ &= C_d(T,b'_d),\
G_a^+ &= C_d(G_a,b_d), & \dot T^+ &= C_d(\dot T,b_d)+C_d(T,b'_d\dot z_d),\
V_a^+ &= C_d(V_a,b_d)+C_d(G_a,b'_d\dot z_d), & V_d^+ &= C_d(\dot T,b'_d)+C_d(T,b''_d\dot z_d).
\end{aligned}
$$

其中 $a$ 是已处理轴，$C_d$ 表示该轴的四点收缩。最终 $V$ 就是 Hessian 方向乘积，不形成完整 $M\times D\times D$ Hessian。联合求值入口可一次读取系数得到值和梯度；AD 降低采用值、梯度、HVP 三个窄入口，减少无用输出诱发的更高阶工作。三个入口消费同一系数与基函数，没有独立拟合导数表。二阶以上规则继续对同一符号多项式求导。

`codegen/casadi/cubic_kernel.py` 负责 C/native 降低，C 运算体由 `templates/cubic/body.c.jinja2` 渲染，外部入口及稀疏形状由 `external.c.jinja2` 渲染。Python 只准备模板数据和连接精确 AD 规则，不拼接 C 循环。内核以真实 `fwd1` C 入口声明导数能力，`enable_fd=False`；值的 forward 规则消费梯度内核，梯度的 forward 规则消费直接 HVP 内核。继续求导使用同一系数的符号多项式，保留三阶及更高阶混合项，不设置二阶截断。HVP 的 C forward 入口还包含方向本身变化的 $H\dot v$ 项；其坐标方向项是三阶张量的双方向收缩。

持久化数学图与数值降低图职责不同。CasADi 模型及 program/bundle 保存标准 MX/SX 函数、紧凑 payload 与 plan，恢复后可继续求导。native 和 C++/PX4 工程在冷构建时从同一 plan 降低 cubic；缓存命中直接读取既有产物。短生命周期的 `External` 节点只服务代码生成，`CodeGenerator` 将模板函数体内联进 `combined.c`，不留下构建目录、临时动态库路径或运行期 CasADi 插件依赖。原生模块保存为原有 native artifact，标准符号模型按原有 CasADi artifact 保存，两者均可搬迁。这不依赖 `JitFunction` 的反序列化，也不将临时外部函数句柄作为可持久化数学图。

CasADi 解释执行和用户直接对标准符号函数调用 `CodeGenerator` 时使用标准图；编译器的 native、C++/PX4 导出路径使用融合降低。融合降低有额外冷构图与宿主 C 编译成本，热路径没有重新拟合或宿主 Python 运算。外部函数导数入口见 [CasADi 文档](https://web.casadi.org/docs/#derivatives)。JAX 保留可组合的原生规则；[JAX FFI](https://docs.jax.dev/en/latest/ffi.html#composing-transformations) 本身不提供这些变换的完整契约。

系数、跨度边界和基函数通过原有 payload/assets 机制保存，恢复时不重新拟合。program 指纹包含准备模块和构图模块，native 指纹扫描真实 codegen 目录，C++/PX4 指纹同时覆盖融合构图源码和 C 模板。加载不设置独立的 cubic 语义版本拒绝策略：不兼容字段或形状在消费路径自然报错；旧保存源码或函数也可能继续执行。新数学实现需从声明重新编译，直接加载旧产物不保证采用当前实现。

构造和边界定义参考 [SciPy make_interp_spline](https://docs.scipy.org/doc/scipy/reference/generated/scipy.interpolate.make_interp_spline.html) 与 [BSpline](https://docs.scipy.org/doc/scipy/reference/generated/scipy.interpolate.BSpline.html)；dot 精度参考 [JAX precision](https://docs.jax.dev/en/latest/201/precision.html)，求导组合参考 [JAX custom_jvp](https://docs.jax.dev/en/latest/_autosummary/jax.custom_jvp.html)。

## 贯穿例子：同一模型的三个交付形态

假设 plan 中有状态 `Root.airframe::position`、动力学导数和输出 `Root.airframe::speed`。以 `PythonTarget(fr.backends.jax)` 编译时，能力矩阵先审核活根，再由 NumPy-like lowerer 选择 `jnp` 拼算子，结构模板输出 Python 模块并由 JAX runtime 承载函数。以 `NativeBatchTarget(batch_size=8)` 编译时，CasADi 根据该 plan 建立函数，再生成 batch wrapper；运行调用接受 `(8, D)` 向量。以 `CppTarget(project_name="flight_model")` 导出时，CasADi project 渲染独立工程文件，工程名只影响导出项目的命名，不把它变成 Python Backend。

## 关键结构与不变量

- `Backend` 的 generator 和 runtime 必须成对；backend 名是 artifact program 身份字段。
- 能力矩阵是显式审核表，新 operation 未登记时 fail closed；方言差异要记录真实数值/导数语义。
- `prune_unused` 同时约束 lowering、资源收集和能力校验；它不等价于第三方编译器优化。
- Native 的 batch 大小属于目标 ABI；C++/PX4 是工程导出目标，不是 Python runtime 后端。
- 自定义 backend 的标识策略需由调用者负责：内置 program key 对已知 lowering 文件做指纹，对未知名称的库标识写为 `custom`；这不等于任意自定义实现源码会自动进入内容键。

## 修改影响与窄回归

新增表达式 operation，要同步 Rust 表达式注册、NumPy/JAX 与 CasADi lowering、能力表和对应测试；新增 target 分支，要同步 compiler 分派、provenance、artifact 键/元数据及导出模板。改变模板或 lower 语义会影响 program 缓存身份；改变 C++/PX4 模板还要验证相应工程产物。

| 变更 | 最窄回归命令 |
| --- | --- |
| Python lowerer、generator 或模板 | `cd packages/fly_ruler && just test-python-one tests/core/codegen` |
| compiler 目标、缓存键或归档流程 | `cd packages/fly_ruler && just test-python-one tests/core/test_compiler_targets.py` |
| Rust plan/operation 或 native FFI | `cd packages/fly_ruler && just _test-rust` |

新增目标后还需运行包级 `just check` 和 `just test`，覆盖类型检查、Rust 与下游教学示例。

## 相关页面

- [编译与计划](../core/03-compile-plan.md)：lowering 的输入 plan 从何而来
- [后端与代码生成](../core/04-backends-codegen.md)：后端入口和扩展清单
- [运行时 ABI](10-runtime-abi.md)：生成函数的数组输入输出约定
- [产物生命周期](11-artifact-lifecycle.md)：生成物如何寻址和加载
- [代码生成教程](../../../guide/components/core/05-codegen.md)：用户侧目标选择与导出
