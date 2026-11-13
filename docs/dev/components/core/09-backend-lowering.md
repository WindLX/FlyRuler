# Backend lowering 与目标分派

本章沿着 `Backend` 的生成协议追踪表达式如何成为可调用 Python、native 扩展或可交付工程，并说明能力检查和缓存身份的边界；用户侧目标选择见[代码生成教程](../../../guide/components/core/05-codegen.md)。

## 源声明、数学准备与目标布局

声明只保存网格、采样、方法与边界规则；`compiler/_prepare/_interpolation.py` 完成 not-a-knot 样条数学准备，结果随 `ModelProgram.resources` 保存。生成分析接收这份完整准备资源，再按执行切片选择活资源；它不从原 Python 回调重建资源，不调用 SciPy。

准备资源保存控制系数、原始 knots、局部跨度及基函数多项式，原样保留已有数学算法。线性边界延拓的局部系数投影和原控制点具有明确数学含义。CasADi/native 所需的边界模式标志与 knots 拼装归生成实现；CSC 通道排列、紧凑资源打包、共享函数布局仍由原后端处理，不写回模型数学资源。

低层生成器若直接接收 Rust 源计划，必须显式传入已准备的资源映射与资产；缺少 cubic 准备结果明确失败，不在生成阶段隐式补算。`_AssetManifest` 仅选择目标活资产，模型保存不经过该筛选。

## 源码阅读表

| 源码（相对 `packages/fly_ruler`） | 阅读重点 |
| --- | --- |
| `python/fly_ruler_core/codegen/protocols.py`、`runtime/protocols.py`、`backends.py`、`targets.py` | `BackendGenerator`、`RuntimeOps`、`Backend` 的配对关系与 target 类型 |
| `python/fly_ruler_core/compiler/generation.py` | 目标生成与既有后端协议分派 |
| `python/fly_ruler_core/codegen/expressions.py`、`codegen/python/analysis.py`、`codegen/capabilities.py` | 共同活根、阶段变体、一次编译内的分析复用与能力验证 |
| `python/fly_ruler_core/codegen/resources.py`、`codegen/python/resources.py` | 类型化资源布局与后端资源初始化 |
| `python/fly_ruler_core/codegen/python/generator.py`、`numpy_lowering.py`、`casadi_lowering.py` | 计划调度与表达式方言转换的分界 |
| `python/fly_ruler_core/codegen/casadi/blocks.py` | Block 策略、最小依赖、阶段共享与局部函数初始化 |
| `codegen/casadi/functions.py`、`artifacts/casadi.py`、`runtime/casadi.py` | 符号构图、文件编解码与执行适配 |
| `python/fly_ruler_core/codegen/casadi/units.py`、`native.py`、`project.py` | C 符号/文件计划、native 构建、C++ 与 PX4 工程生成 |
| `python/fly_ruler_core/codegen/python/templates/`、`codegen/casadi/templates/` | 生成模块、CMake、Python wrapper、PX4 文件的实际产物形状 |
| `python/fly_ruler_core/artifacts/store.py` | system、plan、program 键及发布依赖 |

## 调用链：计划到目标

```mermaid
flowchart LR
  A[SystemIR] --> B[compiler.prepare]
  B --> C[ModelProgram / Rust CompiledPlan]
  C --> D{compiler.compile / projects.export}
  D -->|PythonTarget| E[能力检查与 lowering]
  E --> F[ArtifactDraft]
  D -->|NativeTarget / NativeBatchTarget| G[CasADi 函数]
  G --> H[生成 C + wrapper + CMake]
  D -->|CppTarget / Px4Target| I[CasADi 工程模板]
```

`Backend` 配对生成器与执行 provider 工厂。生成器只拥有 `emit`，独立的 `BackendRuntime` 只拥有 `bind` 和数组操作；绑定路径不持有 `Backend`，也不反向导入 codegen。NumPy/JAX 生成只渲染源码；CasADi 生成仅执行符号构图；native 生成只构建扩展，不加载新扩展或分配执行工作区。

`compiler.prepare` 先把系统 IR 固定为携带 Rust plan 的模型程序；`compiler.compile` 再按目标类型进入 Python、native 标量或 native batch 分支。Python target 用其 `Backend` 生成模块；内置 `targets.numpy/jax/casadi` 是内置后端的简写目标。生成器用 `_flow_nonzero` 表达非零时长流，零时长由入口分流。

Native 路径以现有 CasADi 函数集为中间层，随后导出 C 并构建扩展。公开编译返回 `TargetProgram`，运行调用需显式 `runtime.bind`；目标类型与执行策略从保存目标恢复。`CppTarget` 与 `Px4Target` 属于 `projects.export`，返回源码工程而不是运行实例。生成新目标直接消费已有 `ModelProgram`，无需重新声明系统。

已有 CasADi TargetProgram 的派生目标接缝可复用保存函数图与算子需求快照。内部 `_analyze_plan` 在明确收到保存快照时不重新解析提供者；缺省路径保持原 resolver。资源集合非空或任一固定 literal 载荷元素数大于零时，native 资源降低仍需重建表达式，按原生成规则检查提供者。该接缝不改变 lowering 算法、数值函数、资源数学或模板。

## Lowering 前的能力契约

`_validate_backend_capabilities` 在渲染前确认操作在所选方言中有经过声明的语义。它维护显式 operation 集合及按 backend 列出的不支持原因；遇到 Rust 新增而尚未登记能力语义的 operation 同样失败，避免误把缺少语义当作漏写某个 NumPy/CasADi 调用。错误带 backend、operation、模型路径和原因，便于从表达式根定位。

`_PlanExpressions` 一次读取 Block 程序，以 Rust 执行切片选择连续、约束、动力学、start 与 final 阶段根，同时保留 Jacobian 查询的展开表达式。启用 `prune_unused` 时只选择活根；关闭时保留完整计划。能力检查、资源定位与阶段 SSA 消费同一视图，故死分支上不支持的算子不会阻断裁切构建，活分支仍会失败。遍历按 Block/查询作用域内的 `(kind, expr_id)` 去重，Signal 包装和内部 Expr 分别访问，不跨作用域误合并。NumPy 没有系统级 Jacobian 自动微分支持；CasADi 的 SX 对若干索引、round、stop-gradient 等操作也有明确限制，详见 `capabilities.py`，不要依据 API 名称猜测语义。

## 方言 lowering 与结构生成

Python generator 负责变量解包、block phase 调度、系统函数、积分入口及模板上下文；表达式 lowering 负责把单个计划节点拼为 `np`、`jnp` 或 `ca` 表达式。结构问题（块次序、布局、入口根）应查 generator 和模板；算子值及导数语义应查对应 lowering 和能力矩阵。模板生成的模块同时携带资源初始化、向量 pack/unpack 和连续/离散/约束函数。

`codegen/casadi/functions.py` 从同一计划构造 continuous、constrain、discrete、flow 和 observe 函数。Native 生成器先从同一 plan 将 cubic 降低为模板融合节点，保留其他算子的原图，再通过公共 C 发射计划生成 `units/*.c` 与单文件汇总入口 `combined.c`，创建 `model_info.json`、pybind11 `wrapper.cpp` 和 `CMakeLists.txt`，然后编译成由 `_native_module_name` 确定名称的扩展。batch target 把固定 `batch_size`、线程数与构建类型注入 wrapper 和工程参数。独立 C++ target 走 `codegen/casadi/project.py` 的 CMake 工程模板；PX4 target 走 module 模板并采用 PX4 外部模块布局，这两者的构建入口与依赖不同于 Python runtime。

## 编译分析与资源的生命周期

`_PythonPlanAnalysis` 拥有共同表达式视图、能力集合、`_ResourceCatalog`、`_MatrixAnalysis`、阶段 SSA 程序和 CasADi Block 编译决策。本次生成操作通过局部变量显式传递这份分析，以便从 canonical 图生成 fused C 图时复用；`RuntimeFunctions` 和 `CasadiFunctionSet` 只承载执行函数，不携带编译上下文。归档不保存这些分析对象，恢复后需要 C 冷构建时才按 plan 重建。

数值 intake 位于 `api/_assets.py` 和 `api/_values.py`：声明作用域收集器为数值数组创建含来源角色的 inline/external 引用，`_normalize_default` 统一参数、连续和离散状态的数值及 shape 校验。Python 声明直接写 Rust builder；FFI 的数值操作数转换调用 `_literal_payload`，只传递资产元数据；资产由本次声明收集器拥有，不维护平行建模图。静态 shape/axis 属性保持普通 IR 字面量，算法构造不物化成大表；作用域外表达式仍可在之后的模型中使用。

`_AssetManifest.from_plan` 统一收集默认值、资源 payload 和表达式字面量的资产引用；模型归档保存完整资产，目标生成才按执行切片与活资源映射筛选。inline 与 external 编码均保留身份，只有 external 数组进入 `assets.npz`。普通 Python 目标将字面量数组放在模块初始化的 `_LITERAL_ASSETS` 中，不在每次计算时加载或重建。

native 专用 lowerer 将活字面量与既有固定表绑定到同一资源输入；`_NativeResourceEntry.source_assets` 记录布局视图来自哪些声明资产。目标数据允许 dtype 规约、通道重排及对齐，不直接复制包含默认值的源 NPZ。数值准备、资产来源与两个部署 adapter 分工明确，默认值不进入只读区。可变矩阵的结构不能从初值推断。

`_ResourceCatalog` 只解析所选活资源，把持久化字段变成矩阵资源 `_MatrixResource`、基础节点表 `_InterpolationResource` 或带局部基函数的 `_CubicResource`。网格形状、通道数、cubic 局部基函数和共享轴几何身份只准备一次，canonical 与 fused 渲染共用。大表仍保留 payload 引用，不先转成 Python 列表再丢弃。`codegen/python/resources.py::_render_resources` 负责数组方言、共享轴函数及 symbolic/fused 构造器选择；渲染结果 `_ResourceCode` 显式包含初始化源码和它声明的共享轴函数名，不修改 lowerer 状态；生成器绑定这些结果，不解释 cubic 字段或后端模块路径。声明与持久化格式不变，恢复不重新拟合。

预算按实际 DAG 节点身份计数，SSA 按表达式语义消重，Block 策略按阶段执行成本决策；三者回答不同问题，不能用一个全局节点集合替代。

## 逻辑矩阵与紧凑存储

`fr.math.matrix` 只转发到 `api/_matrices.py::declare_matrix`。这一层保留符号、Bool 和作用域外表达式的原有契约；作用域内实数常量与矩阵表共用 `_PreparedMatrix`：先确定逻辑 shape 与系数布局，再登记资源。`api/_interpolation.py::_prepare_interpolator` 统一校验网格并快照源数据，不在两个声明入口各写一套查表校验。静态资源登记为 `ResourceKind::Matrix`，Rust 的输出维度为 `Dimension::Matrix(m,n)`。资源持久化逻辑 shape、可选 CSR 结构和紧凑系数来源；`_ResourceCatalog` 从 ModelProgram 的准备资源解码为 `_MatrixResource`，其插值部分仍是既有 `_InterpolationResource/_CubicResource`。常量与表不新增平行查表算法，也不把长度 `nnz` 的 Signal 假装成二维矩阵。矩阵输入/端口维持原数组 ABI。

对表值 $V$，静态结构为 $S_{ij}=\bigvee_{k\in\text{grid}}(V_{kij}\ne0)$；只归并网格轴，不归并矩阵轴，不做阈值近似。每个可能非零位置形成一个插值通道，查询、系数过零和状态链式项仍参与原生 AD。未知符号项和参数默认值不用于证明恒零；现有完整矩阵表达继续有效。

`_analyze_plan` 从一次解码的 `_ResourceCatalog` 建立 `_MatrixAnalysis`。`_matrix_view` 迭代跟踪局部资源/转置链，并按表达式身份缓存结果，能力检查和 lowering 共同消费同一份 shape 与视图，不再分别扫描原始资源或重复递归展开。物理端口仍是普通数组边界，不从端口的编写期表达式推断稀疏存储。NumPy/JAX 的 SSA 降低使用紧凑系数表示，并在乘法处消费静态行列索引，结果/端口需要矩阵时才物化普通二维数组。转置只改变索引视图，不在每步重排系数。JAX 用 gather、乘法与 scatter-add，未引入实验性 sparse 类型；多右端项按整批列计算，不对 nnz 做 Python 标量循环。能力检查拒绝未覆盖的稀疏代数，而非在 lowering 中静默稠密化。

CasADi 的资源初始化将全部静态节点/样条系数按 CSC 通道一次预排，直接构造原生稀疏 MX，乘法/转置使用后端矩阵运算。稀疏结构是矩阵资源内部的 `_MatrixSparsity`，不另建独立资源种类、句柄或稀疏乘法算子。资源存储、实现指纹、源生成和恢复仍走同一 artifact 链，新进程从模型资源重建，不能依赖上一次编译进程的矩阵缓存。

静态通道排列 $P$ 与插值交换：$P T(q)=(1-w)P t_i+wP t_{i+1}=T_P(q)$。`_render_resources` 只在模块初始化时预排节点/样条系数；`_CscMatrixLayout.construct` 直接接收 CSC 系数，不再执行动态 `values[order]`。原资源仍保留模型的逐行顺序，普通通道表、不同矩阵结构和直接观测不能被全局改序。JAX/NumPy 使用各自的静态索引，没有额外 CSC 转换。运行参数及符号矩阵不满足固定表预排条件，继续作为完整可变输入。

`PyResource` 的输入坐标数来自声明元数据，保存为确定的 `usize`；常量矩阵为零坐标。`resource_call` 的 Rust 元数据推断逐轴核对标量形状，因此从 Python 声明或持久化 IR 进入的非标量坐标都会在后端生成之前拒绝，NumPy/JAX 不再静默取第一项。

## 多线性资源的导数图

CasADi 的 `linear` 资源在 `codegen/casadi/resources.py` 构图；一维直接读取原节点多通道插值，多维继续使用显式轴权重乘积。Python 模板只传入网格和各输出通道的 Fortran 序列。SX 函数和 MX 视图共享 canonical 图；native/C++ 从同一资源语义构造带只读输入的派生图。各轴的一维线性插值把物理坐标 $z_j$ 映射到分数节点坐标 $q_j$：内部节点恰好映射到整数，表外继续线性外推。选择下胞索引 $i_j=\min(\max(\lfloor q_j\rfloor,0),N_j-2)$，令 $s_j=q_j-i_j$，胞内表达式为：

$$
F(z)=\sum_{\epsilon\in\{0,1\}^n}V_{i+\epsilon}\prod_{j=1}^n s_j^{\epsilon_j}(1-s_j)^{1-\epsilon_j}.
$$

索引选择的 AD 为零，坐标的一维插值在开胞内的二阶导数也确实为零。跨轴混合导数由显式权重乘积产生。不要把整张多维表替换回默认 `linear` 插值器再依赖其高阶 AD：一阶值正确不能推出导数图可继续求导。

一维分支在 `build_linear_interpolant` 中只构造一个原节点多输出插值器，输出函数保留 MX 调用边界，SX 调用与 C 生成继续消费同一数学图。它不再构造坐标插值器、两次整数节点读取及外层加权；多维仍使用上述显式权重。静态预排只改变系数存储，$d(Pv)=P\,dv$，不停止查询、向量或参数的导数。对内部 $q(s)$ 与 $x(s)$，胞内二阶方向导数为：

$$
\frac{d^2y}{ds^2}=M(q)x''+2M'(q)q'x'+M'(q)q''x.
$$

非线性调度、非零参数更新、共享普通通道表、不同矩阵结构与显式矩阵输出的回归位于 `tests/core/test_linear_resource_pipeline.py`。它核对 SX/MX 的 Jacobian/JVP/VJP/HVP、保存函数及生成 C；另检查一维图只有一个节点插值器、乘积路径没有 `nnz` 长度的查询后排列，而不只比较两份相似数值实现。

常量只保存原节点，以网格的 Fortran 顺序排列节点、节点内交错输出通道。运行时由各轴索引计算节点基址，读取当前胞的 $2^D$ 个节点向量，再做显式权重乘加。内部节点使用右胞，最外侧节点及表外使用端胞。读取索引由 `floor` 截断导数，混合项仍来自权重；不使用会截断高阶 AD 的独立导数表。

CasADi 以 `never_inline` 的 MX Function 保留向量和局部读取，通道乘加生成循环，不为每个输出创建 SX 标量加权式。存储是 $M\prod_j N_j$ 个表值，不再预打包 $M2^D\prod_j(N_j-1)$ 个角点。模块源码也只读取一次表 payload，不为每个通道生成一个加载表达式。构图模块参与 program 指纹；恢复旧序列化图不会采用新表示，应从声明重编译。NumPy、JAX 在各自模板中按角点权重求值。JAX 保留胞内混合导数；native 执行生成的数值与导数图，没有独立的运行期 AD 接口。一致性回归应覆盖表值、第一阶控制效能、外层混合 AD、节点单侧、外推与生成 C 的导数求值。

## MX 系统图与共享积分

系统追踪使用 MX 符号，字面常量和零张量使用 DM，避免把 SX 与 MX 混入同一算式。已有小型 SX 叶函数仍可通过 Function 调用嵌入，SX 调用方也可穿过 MX Function 继续求导；没有强制 `expand()`。矩阵乘法按 $AB=(B^T A^T)^T$ 降低，使输入/参数的行主序 reshape 与转置相消，直接读取原扁平向量；输出仍按原 ABI 打包。56×544 样本的 C 工作区由约 30,576 个数降为 57 个数，避免每次复制整张参数矩阵。系统级 Jacobian 查询使用同一 MX 追踪域，SO3 切空间映射和行主序公开 ABI 保留。`solve` 与 `inv` 按静态矩阵/RHS 形状共享一个 MX QR 求解叶函数；该叶函数保留调用，因为默认 MX QR 没有 `eval_sx`。这样 SX 调用方仍可求 Jacobian/HVP，生成 C 和序列化使用同一求解图；`inv` 通过求解单位矩阵实现，不改为另一套数值公式。

生成模块提供独立的 dynamics dependency slice。CasADi 将其构造为一个 `dynamics_fn`，将约束构造为 `constrain_fn`，再把两者作为函数依赖传入原有 tableau 装配。RK4 的四个 stage 各调用同一 RHS，但输入是各自的绝对时间和阶段状态。RHS 不消费观测切片，也不缓存上次状态结果；全量参数向量作为原有 ABI 输入传递，不在每次阶段重新按路径打包。

`flow_integrated(t,x,xd,u,p,h)` 只有一份积分函数体；`flow_fn` 用真正的 MX switch 在 $h=0$ 时返回未经投影的 $x$，不计算 RHS 或约束。`discrete_fn` 调用同一 `flow_fn(...,dt)`，然后按原规则合并步初与步末采样。端点输出仍在离散历史提交前、使用旧 `xd` 计算。函数调用结构随 CasADi 序列化和 C/native 发射保存，不只是在 Python helper 层复用。函数持久化由 `artifacts/casadi.py` 统一负责：可用入口由同一个 `StringSerializer` 编码为标准 CasADi 向量流，显式写完临时文件后替换 `function_graph.casadi`，不依靠析构触发刷盘。`StringDeserializer` 恢复共同依赖的对象身份；缓存命中与 bundle 加载不再执行生成源码或重建局部内核。原来的单入口文件仍按原签名保存，既有 artifact 文件校验覆盖 `CASADI_FUNCTION_GRAPH` 角色。

资源、RHS、积分体与零时长 switch 保留调用边界；最外层四输出装配不强制 `never_inline`，让 SX 调用方消除未消费的输出。否则，对某个输出求高阶导数时可能连带生成其他观测 Jacobian 的导数，显著扩大 C 函数。

MX 的目的在于保留张量与可微函数边界，降低构图及 C 编译规模；它不自动保证每个小算子的执行更快。性能复现入口是 `packages/fly_ruler/benchmarks/compilation/hybrid.py`，分别报告声明、符号构图、native 冷构建、最大 C 函数、主进程/最大子进程 RSS 与预热后 100 次运行原始系列。保持 Release/O3，不启用 fast-math。

## Block 的确定性 SX/MX 策略

`CompileOptions.casadi` 保存不可变 `CasadiOptions`，覆盖映射在构造时复制；`codegen/casadi/blocks.py` 的 `_BlockCompilation` 先用原声明 IR 的 Block 集合验证精确路径，再消费实际依赖切片的局部 SSA。它拥有表示与内联策略、最小依赖绑定、阶段函数共享和初始化名称；通用 generator 只提供带类型的 `_BlockVariant` / `_BlockPhase`，不再组装 CasADi 专属上下文字典。`Analysis.casadi` 持有这一编译计划，`_BlockDecision` 对同一 Block 只决策一次，canonical 构图复用决策；native 资源派生图独立使用 MX 保留参数化读取边界，不更改用户 canonical 的 SX/MX 配置；各 phase 仍独立计算，不能把观测重新带入 RK 动力学。

策略顺序是精确覆盖、强制默认模式、auto 保护集合、已知 SX/成本能力、标量预算。保护集合包含全部 matmul、求解、稀疏乘积、插值和嵌套系统导数。auto 不识别运行参数默认值，也不做计时试编。当前策略版本为 1、内部预算为 1024。每个实际生成阶段内部按 SSA 的语义 CSE 去重，再累加阶段成本；同一表达式跨两个实际阶段执行时计两次。逐元素运算按输出元素数计，归约按参与元素的合并次数计（mean 另计除法）；静态索引、reshape、transpose 与拼接不计算术。未知成本或未声明 SX 能力使用 MX。自定义 `call` 没有独立 SX 生成声明，auto 为 MX、强制 SX 明确失败；原 provider 能力和最高 AD 阶数继续审核。

Block 编译 module 为每个阶段建立 SXFunction 或 MXFunction，只传该阶段实际读取的状态、输入、参数和时间。同一 Block 内，若两个阶段的降低程序、结果顺序与实际依赖端口完全相同，则复用一个函数体；不跨 Block 合并。每次调用仍传入当前阶段参数，这不是运行结果缓存。矩阵依赖以行主序扁平参数传递，函数内部恢复逻辑 shape，调用端与 matmul 的转置相消。Block 函数的表示选择不等于强制保留调用：装配时内联 MX Block 和极小 SX Block 表达式，较大的 SX Block 保留默认调用（不强制 never_inline），避免 MX 依赖函数为输入保守分配整张大参数矩阵的中间工作区；MX 矩阵原语仍是矩阵原语，资源、求解器和共享 RHS/积分边界继续保留。小 SX 函数不被统一设为 never_inline，高阶 AD 可以删除未消费输出。

每次渲染返回自己的 `_RenderedBlock(source, initializers)`，初始化列表不存进可复用的 Block 分析；只保留表示和阶段程序的结构缓存。生成模块只暴露一个 `_initialize_casadi_blocks()` 初始化入口；运行适配器在绑定用户算子后调用它，统一构造函数映射，不再用跨模板的 initializer 列表约定。QR 求解叶的初始化源码由 lowerer 显式提供，`imports` 仅声明导入。

规范配置（覆盖键排序）与策略版本进入 CasADi program 内容键；内部用不可变 `_BlockDecision` 元组传递最终决策，只在生成源码、manifest 和报告处转换为字段记录，读取时由 `_restore_block_decisions` 统一还原。恢复不重新猜测模式。`model.sx/model.mx` 决定外部符号变量和打包，内部 MX 主图与局部表示是独立维度。

## C 符号计划与独立编译单元

`codegen/casadi/units.py` 是 native、C++ 和 PX4 的共同发射边界。CasADi `CodeGenerator` 先消费完整函数集合一次，保留其全图函数/常量去重；随后用 Tree-sitter C AST 建立文件作用域的定义、类型声明、函数调用与数据引用。大型数值初始化只保留不透明 payload：CodeGenerator 保留的数值/稀疏数据由其生产契约识别，其他常量逐 token 检查；解析视图保持字节偏移，实际输出仍使用原始值，不为数百万常量创建 AST 或正则回溯栈。分析结果先组成 `_CProgram`（声明、定义、引用及工作区），再由纯内存规划产生 `_CSourcePlan` 与带类型的 `_CSourceFile` 唯一归属；最后一次 `write(directory)` 写出头文件、源码、JSON 和归档。分析与物理分配不访问文件系统，native、C++ 和 PX4 仍只消费 `_emit_c_units` 返回的 `_CompilationUnitPlan`。共同头文件显式提供跨单元函数声明和只读数据的 `extern` 声明。函数体和浮点字面量按原 AST 范围保留，不按正则或行号截断函数，也不为每个顶层入口重新调用 CodeGenerator。

物理清单包含 `model_api.c`、各 `kernel_N.c`，以及实际需要的数据/辅助文件。大于 64 KiB 源文本的单个常量数组独立放入 `data_<symbol>.c`，小型数据合并到 `data.c`；不把一个大数组重复到各计算单元。小型无局部静态状态的 CasADi 辅助函数放在内部头文件作 `static inline`，避免每次小矩阵/复制调用跨文件跳转。它们和表数据不是同一种共享策略。

融合 cubic 模板用保留给编译器的 `flyruler:shared-readonly` 标记声明系数数组地址不可观察。该 pass 核对 `static const`、完整类型/维度与数值字面值，在 AST 作用域内显式重绑到唯一全局只读符号，使值、gradient 和 HVP 共用一份系数表。匹配不做浮点近似；未标记的 provider 局部静态对象不合并，不改变其地址和状态语义。普通 CasADi DM 常量仍由 CodeGenerator 的已有去重处理。

默认 C 发射使用 `with_mem=True, force_canonical=True`，保持原 `casadi/mem.h` 描述表与 canonical sparsity ABI。资源 ABI v1 则显式使用 `with_mem=False, force_canonical=False`：完整资源向量的 canonical sparsity 本身会生成与表规模相同的整数数组，因此采用紧凑描述，不再提供 `*_functions()` / `casadi_alloc` 便利表。生成的 wrapper 使用原始数值函数、`*_checkout/release` 和 `*_work`，不通过该便利表。版本及 `with_mem` 状态写入 `units/plan.json`；无资源模型保持原始数值函数签名。工作区尺寸从生成头文件的 `*_SZ_ARG/RES/IW/W` 读取，C++ wrapper 不再把解释器 `Function.sz_w()` 当作实际 C 工作区；native wrapper 继续读取 `*_work`。计算函数的 `arg/res/iw/w/mem` 显式传递，各模型、线程和 batch 样本拥有原来的可变工作区，只读表共享。AD 在完整 CasADi 数学图上先完成，物理单位计划不承担第二套导数实现。

`templates/c_units/model_internal.h.jinja2` 与 `combined.c.jinja2` 只规定 include guard、声明位置和汇总入口的固定文本。AST 绑定、内联判定和文件归属仍在 Python 计划中完成；函数体、大表与浮点字面量直接写入物理单元，不经过模板重排。`units/plan.json` 继续用 JSON 编码，归档继续用 ZIP；发行验收按源码中的模板路径清单核对 wheel/sdist，不维护固定模板数量。

`units/plan.json` 只记录符号、源文件、依赖和实际 C 工作区，不声明 LTO 是否启用；IPO 是 CMake 工具链设置，实际命令以构建日志为准。

CMake 只编译计划中的单位，不编译汇总 `combined.c`；native 将 C++ wrapper 排在源码清单前部，使它能与独立 C 内核并行，而不是等所有 C 单元结束才编译。native 使用 pybind11 `NO_EXTRAS`，默认关闭跨单元 IPO；显式用户 CMake 设置仍由原配置接口传递。独立 C++ 工程在未指定单配置构建类型时默认 Release；PX4 使用外部工程工具链。源码单位和计划使用 ZIP_STORED（只打包，不在冷路径压缩大表），通过 `GENERATED_C_UNITS` 归档进现有 manifest 的文件校验，工程缓存恢复从该归档重建单位树，无插件扫描或新增哈希门禁。公开模型调用保持；资源 ABI v1 在内部 C 入参末尾追加只读资源，flow 的资源输入位于 duration 后。无资源模型不追加资源输入。

分单元不拆开一个巨大算术函数，因此先用 Block 策略和结构化资源控制函数规模，再利用独立 C 单元并行构建。可复现的并发基准为 `benchmarks/compilation/units.py`：同一份合成八 Block 源码按 1/2/2/1/1/2 任务顺序交错重编译，记录墙钟和各进程 high-water RSS，不设置资源限制。

## 紧凑矩阵乘积的导数

### 纯观测是独立的结果闭包

Rust 的 `ExecutionSlices.output` 仅以公开输出为根；既有 `observation` 仍包含 effects，供原步末调度使用。FFI 的 `output_slice` 和 `has_output_slice` 将纯输出能力交给 generator；`_observe` Block 变体复用相同路由和两阶段调度，不借用包含转移的 `_final`。`prune_unused=False` 也不扩大纯观测的结果契约。旧编译计划没有此切片时保留能力缺省，不把空切片误当可求值的新入口。

`RuntimeFunctions.observe_fn`、CasADi numeric/SX/MX、native/batch 和 C++ 的 `observe` 都只返回 `y`。它们独立生成，不调用完整连续函数、积分器或状态转移；输出的真实依赖仍保留。CasADi 单文件角色 `OBSERVE_FUNCTION` 与共享函数图共同保存新入口，恢复按文件角色区分三、四或五个根，缺失共享函数图时拒绝恢复并要求重新编译。native 的独立入口使用 `*_work()` 工作区和原只读资源绑定；批量行共享不可变资源，各自使用线程工作区。归档及 native 内容身份显式保存 `observe_available`，缺少该标记的 native 产物拒绝加载，不探测模块符号或回退调用完整连续函数。

### 一维 linear 矩阵表按消费者求乘积

`_MatrixAnalysis.products` 保存局部向量乘法的资源视图、原查询调用和右端项，物理端口仍是数组契约。native lowerer 只对一维 linear、非转置、单向量且无同查询多消费者或直接矩阵输出的情况选择融合；ND/cubic、转置、多右端和共享矩阵保留原计算。替换发生在表达式 lowering，随后按实际 Python SSA 引用删除不再使用的整矩阵赋值，不从生成 C 提取数据或反推数学。

对相邻节点和标量权重 $w(q)$，原式与候选为：

$$
[(1-w)M_i+wM_{i+1}]z=(1-w)(M_i z)+w(M_{i+1}z).
$$

`_build_linear_matrix_product` 共用右胞定位、端胞外推与现有资源区，比较整矩阵插值、两节点乘积加权、逐行插值再点积。选择的两节点方案按最多 32 行分块，块内复用行点积循环核；固定稀疏结构读取该行的列索引和 RHS，全零行直接为零。查询权重和 RHS 参与 AD，固定节点不作为用户微分变量，因此仍包含 $M(q)dz+M'(q)z\,dq$ 及内部 $q(x)$ 的高阶链式项。

块数据直接从资源输入做动态连续切片，只把短块视图传给块函数，最外层消费者装配内联到调用图；不先创建完整节点表的中间视图，也不使用会复制或预留整资源区 scratch 的共享输入 Map 包装。块函数按行长度结构共享，点积函数按行长度共享。C 中资源仍是指针，实际工作区由生成头文件及 `*_work()` 决定。`_NativeResourcePlan` 只增加必要行偏移视图，两种部署 adapter 沿用同一布局和绑定。C 发射器仅对保留名称 `native_resources` 及不可微的 `native_resources_*` 子视图移除 nullable 默认零缓冲；同前缀的普通可微输入仍保留原空指针契约。

公开固定种子 221 的 `benchmarks/compilation/matrix_products.py` 使用 26 节点、680×699、float64；固定稀疏表每行 62 项。三个方案各三次独立进程、串行交错，GCC Release/O3、BLAS 单线程，100 次预热后采集 30 组、每组 100 次同步 ctypes 调用，输出均与独立 dense NumPy 对拍。进程不独占主机。中位数取各进程中位数的中位数：

| 存储与方案 | 热调用 μs | 实际 C 工作区 double 数 | 单独 C 编译秒 |
| --- | --- | --- | --- |
| dense：完整插值后乘 | 694.14 | 25,668,701 | 0.149 |
| dense：两节点乘积加权 | 314.54 | 48,276 | 0.262 |
| dense：逐行插值后点积 | 335.87 | 48,275 | 0.274 |
| sparse：完整紧凑系数插值后乘 | 57.72 | 2,319,727 | 11.445 |
| sparse：两节点乘积加权 | 29.25 | 7,006 | 0.316 |
| sparse：逐行插值后点积 | 33.85 | 7,005 | 0.313 |

两节点方案在这两类负载中更快，因此 native 使用它。dense 的工作区由约 205 MB 降至 386 KB，C 源码由约 4 KB 增为 39 KB；调用装配随行块数增长，不随节点总系数数目展开。完整源码、资源和对象体积、生成/编译时长、RSS 与热执行系列保存在 `2026-10-16-matrix-products.json`。这里比较的是生成 C 数值核及 ctypes 调用，不是完整飞机步进，也不据此推断 GPU、多右端或 cubic 收益。

`benchmarks/compilation/observations.py` 进一步通过公开声明构造 680 状态、19 控制、96 输出的合成系统，采用状态相关查询和可变参数，测量真实 native external_npz 扩展。三个独立冷构建、每入口 50 次预热及 30×100 次调用的中位数为：continuous 368.67 μs、discrete 368.93 μs、observe 47.22 μs。三者使用相同当前状态和查询，观测值与独立 NumPy 参考一致；observe 不执行状态推进。原始系列在 `2026-10-16-observations.json`，冷构建中位数 25.07 秒，实际每入口工作区约 393 KB。

分块选择兼顾嵌套模型而非只优化独立点积核：保留整消费者不透明调用曾使模型每入口工作区约 113 MB；完全逐行展开将其降至约 17 KB，但冷构建约 147 秒。32 行分块把冷构建降至约 25 秒，并保留约 47 μs 的纯观测热调用。两种被替代配置的原始记录分别保存在 `2026-10-16-observations-initial.json` 与 `2026-10-16-observations-row-unrolled.json`，逐行核记录在 `2026-10-16-matrix-products-row-unrolled.json`。大型导出 C++ 模型把各入口工作区保存在实例内，应用应在堆上创建实例（如 `std::make_unique<FlyRulerModel>()`），而不是占用有限的线程栈。

矩阵资源保存逻辑 shape、内部行索引与紧凑系数；模型只声明矩阵、矩阵表和普通乘法。结构提取、后端布局及载荷外置由编译器负责，不要求作者维护索引或通道顺序。CasADi 在初始化时将静态表预排为 CSC，NumPy/JAX 绑定静态行列索引；每次只处理查询、系数和右端项，不在执行时扫描矩阵或转换存储格式。

结构来源限定为固定数值矩阵及矩阵表的节点数据；矩阵表取所有节点非零位置的并集，查询相关的系数仍参与求导。`fr.math.matrix` 输入含 `PySignal` 时直接走表达式分支，即使传入 `sparse=True` 也不登记紧凑矩阵资源，不声明或传播结构稀疏元数据。`param/state/dstate` 不提供稀疏声明，其返回信号也没有公开的结构设置接口，继续使用普通矩阵表达与数组 ABI。三者的 `default` 经统一数值资产入口保存，但其中的零不用于推断变量的非零模式；载荷外置不改变这一语义。

对模式中的项 $e=(r,c)$：

$$
\dot y_r += \dot v_e x_c + v_e\dot x_c,\qquad
\bar v_e=\bar y_r x_c,\qquad
\bar x_c +=v_e\bar y_r.
$$

这些规则由后端对相同表达式自动求导，因此 HVP 仍包含系数与向量的交叉项。若 $v=T(q)$，则 $\dot y=M(v)\dot x+M(T'(q)\dot q)x$；$q=q(x)$ 时还有对应链式项，不能把调度查询冻结。插值与乘积可直接以 MX 函数组合，生成局部读取、通道循环和稀疏乘积循环；当前不增加第二套手写融合 native 内核或独立 AD 规则。

结构未保存的位置恒为零，显式保存但运行时系数为零的位置仍可求导。不阈值删除小项；只有所有节点完全相同的系数才可能作精确常量提取，当前通用实现不做近似压缩。

## native 执行上下文与 GIL 边界

扩展模块复用已编译内核和 `shared_ptr<const NativeResources>`。加载器读取模块声明的 `NATIVE_RUNTIME_ABI=1`，每次加载调用 `_create_runtime()`；返回对象的绑定方法由 `RuntimeFunctions` 闭包持有，生命周期跟随模型而非模块退出事件。旧模块未声明此 ABI 时仍使用原入口，不增加旧产物的加载前提。wrapper 模板本身进入既有 native 实现指纹，修改后不会命中旧 native 构建身份。

每个 `NativeRuntime` 拥有五个入口的 `CasadiFnContext`、batch worker 池及一个实例锁。`arg/res` 包含生成子函数使用的指针工作区，必须与 `iw/w` 一样按 `*_work()` 的尺寸配置。OpenMP team 显式使用该池的 worker 数量，不修改调用线程的默认 OpenMP 线程设置；两个实例的 team 中相同 tid 不共享存储。内存 checkout/refcount 的生命周期操作使用模块级短锁，计算不持有此锁；工作区和已取得的 memory slot 由 RAII 释放，初始化失败也回收已取得的资源。

wrapper 持有 GIL 完成输入 buffer 获取和输出数组分配，然后在局部 `gil_scoped_release` 内等待实例锁并执行纯 C/OpenMP。离开作用域先释放实例锁，再恢复 GIL，最后构造返回对象。不可直接给整个绑定添加释放 GIL 的 call_guard，因为数组申请、buffer 请求和 Python 返回值构造仍需 GIL。等待实例锁时持有 GIL 会与正在结束计算的线程形成死锁。

扩展原有模块级数值入口保留，绑定一个明确拥有的默认 runtime；模型加载则创建自己的 runtime。只读资源只初始化一次，不在创建新实例时重复解压。新 runtime 不使有全局可变状态的自定义算子自动可重入。

`tests/core/test_native_concurrency.py` 使用实际 wrapper 加同步 C++ 核探针：不同实例必须同时进入计算区，同实例跨入口峰值只允许一个调用（batch 按 worker 数计）。测试没有用线程池启动成功或耗时阈值代替重叠证据；另外从相同真实产物多次加载，检查上下文身份、数值、返回值与销毁隔离。`benchmarks/compilation/native_concurrency.py` 在真实生成的 float64 正弦组合核上交错测量等总调用数的串行、同实例线程和独立实例线程，保留原始系列；编译与预热不计入热调用。

2026-11-01 的 Linux x86_64、Release、float64 合成核使用 8,192 个元素和 24 层正弦组合；每组共 200 次 Python/native 调用，先每实例预热 100 次，七轮按正反顺序交错。串行、同实例双线程、独立实例双线程的中位数分别为 117.95、122.08、59.08 ms。线程池在计时前创建，编译与预热不计入；主机非独占，最终测量期间本会话未运行其他验证。该结果包含 Python 调用、数组准备与返回值处理，不是纯 C 时序。它说明独立实例对该计算密集型核实现并行，不代表任意模型都有两倍收益。原始系列在 `benchmarks/compilation/2026-11-01-native-concurrency.json`；初次观测另存 `2026-11-01-native-concurrency-initial.json`，初次观测可能与收尾回归重叠，不用于最终对照。

## 合成规模测量

### 一维直接查表与静态预排

`benchmarks/compilation/linear_preparation.py` 分别测量旧坐标定位/整数读取图、仅直接查表、仅静态预排，以及实际 `matrix_table` 声明的组合。固定种子 211、26 个非均匀节点、680×680、每行 62 项（42,160 个系数）、float64。2026-10-16 的 Linux i9-14900K/GCC 16.2.1、CPU 8–11、Release/O3、关闭 IPO 条件下，每个组合三个新进程串行运行；每进程 50 组、每组 100 次 C 调用，先对每进程取中位数，再取三进程中位数。主机非独占，测量期间本会话未并发运行回归。

| 计算路径 | CasADi 经 Python 调用（微秒） | 纯 C 调用（微秒） | C 工作区（实数个数） |
| --- | --: | --: | --: |
| 纯查表：旧定位/读取图 | 157.01 | 80.49 | 210,808 |
| 纯查表：实际 `interpolator` 声明 | 93.22 | 35.83 | 127,165 |
| 查表＋矩阵乘：两项优化前 | 176.34 | 104.61 | 253,648 |
| 查表＋矩阵乘：仅直接查表 | 100.37 | 51.88 | 127,163 |
| 查表＋矩阵乘：仅静态预排 | 150.29 | 86.99 | 211,488 |
| 查表＋矩阵乘：实际 `matrix_table` 声明 | 83.17 | 38.42 | 87,045 |

各路径都只保存原来的 1,096,160 个节点系数。组合路径将查询后的整向量排列从一次降为零，数据插值器从两个降为一个；CMake configure＋Release build 的三进程中位数为 2.59–2.89 秒，最大单个构建子进程峰值为 372–377 MiB。实际公开声明还包含 IR 与生成模块准备，构图时间不能与手工基准图直接比较。

纯 C 列由 canonical CasADi 图直接生成，通过独立 C++ 驱动调用，不含 Python wrapper、模型 bundle 或只读资源包加载。native 只读资源派生图的布局与端到端费用按[代码生成与产物](/guide/components/core/05-codegen)单独核对；这里的局部核收益不表示完整 LPV、RK4 或仿真的相同倍率。完整时序、构建、存储与 RSS 在 `benchmarks/compilation/2026-10-16-linear-preparation.json`。

### 统一矩阵的 CUDA 执行

`benchmarks/compilation/matrix_resources.py` 支持 NVIDIA GPU；`--jax-platform gpu` 显式选择 CUDA，不使用同时探测 CUDA/ROCm 的 `JAX_PLATFORMS=gpu` 别名。安装采用 [JAX 官方 CUDA wheel 路径](https://docs.jax.dev/en/latest/installation.html)，以下命令在根工作区的共享环境运行，不执行会裁剪 GPU 插件的依赖同步：

```bash
uv pip install --python .venv/bin/python 'jax[cuda13]==0.11.2'
CUDA_VISIBLE_DEVICES=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 \
  .venv/bin/python packages/fly_ruler/benchmarks/compilation/matrix_resources.py \
  --backend jax --jax-platform gpu --storage sparse \
  --workload interpolation --output /tmp/matrix-gpu-model
# 加 --jax-baseline，并使用新的 --output 目录，运行独立稳定原语基线。
```

2026-10-16 的实测使用物理 GPU1 RTX 5090、驱动 615.78.08、JAX/jaxlib/CUDA13 plugin 0.11.2、float64、关闭显存预分配。固定种子 214、26 节点、680 列、每行 62 项；方阵有 42,160 项，矩形为 320×680、四右端项。对照为独立的 gather/multiply/scatter 稳定原语实现，使用相同紧凑节点数据，不调用模型生成器。每个配置三个新进程，串行交错执行；每进程五次值预热，AD 首次编译执行不计时，再各采集 30 次 `block_until_ready()` 同步样本。表内为进程中位数的中位数，单位 μs：

| 工作负载 | 值：稳定基线 → 统一矩阵 | 四方向 AD：稳定基线 → 统一矩阵 |
| --- | --- | --- |
| 680×680 固定矩阵乘法 | 41.58 → 42.48 | 20.46 → 20.88 |
| 680×680 插值＋乘法 | 100.04 → 80.07 | 102.68 → 73.05 |
| 32 步 RK4/scan | 1,897.34 → 1,954.71 | 3,618.15 → 3,671.17 |
| 320×680 插值＋四右端项 | 95.10 → 82.41 | 113.24 → 87.92 |

插值乘积有收益，纯乘法接近基线，RK4/scan 的值及 AD 分别约慢 3.0% 和 1.5%，因此保留现有稳定原语实现，不据局部核结果宣称完整仿真加速。固定矩阵的 Jacobian 和固定方向可以常量折叠，其 AD 时间不代表一般动态系数求导成本。RK4/scan 是固定查询下的合成 $dz/dt=A(q)z/680$，步长 0.01，返回 32 步完整轨迹。

完整原始样本、版本、首次 JIT/AD 编译、源码/资产体积及进程 RSS 位于 `benchmarks/compilation/2026-10-16-matrix-resources-gpu.json`。值由独立 dense NumPy 公式核对；四方向 AD 以中心差分（步长 $10^{-5}$）核对，最大绝对误差约 $2.99\times10^{-10}$。RSS 包含声明和 dense 参考计算，不是 GPU 峰值显存。主机非独占，本测量串行期间未同时运行本聊天的其他测试或基准。

### 结构化图与多编译单元

2026-10-16 的复现使用 Linux x86_64、CPU float64、GCC 16、四核亲和性、两任务 CMake build，保持 Release/O3，无 fast-math。基线是 PyPI 0.1.3（原 pybind11 extras），候选使用默认 auto Block 策略与多编译单元，默认关闭 IPO；每个对照分别运行三个新进程，表内取中位数。该系列关闭持久缓存（当时入口为 `cache_policy="off"`），冷 compile 不含 artifact 的持久化发布；这些数据衡量结构化图与分单元实现，不是后续内部 module 重构的重新测量。运行时间是在五次预热后的一百次调用中取中位数，再对三个进程取中位数。最终候选的各次计时串行进行；机器没有独占条件，旧基线与中间候选的主机负载也未严格控制。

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

后端无关的 `codegen/resources.py` 负责节点/输出布局校验与 payload 装配，在资源声明时用 SciPy `make_interp_spline(..., k=3, bc_type="not-a-knot")` 逐轴解带状插值系统。令一维配点矩阵 $A_d[j,i]=B_{i,3}(x_{d,j})$，各轴依次解 $A_d c=y$，等价于张量积系统但不显式构造 Kronecker 矩阵。输出通道作为右端的尾部轴保留；默认 polynomial 外推的系数张量与原表具有相同形状。

$$
S(z)=\sum_{i_1,\ldots,i_D}c_{i_1\ldots i_D}\prod_{d=1}^D B_{i_d,3}(z_d).
$$

一轴的 clamped knot 向量为 $[x_0,x_0,x_0,x_0,x_2,\ldots,x_{n-3},x_{n-1},x_{n-1},x_{n-1},x_{n-1}]$；四节点时只保留两端各四次。原网格点与样条结点是不同概念：not-a-knot 省去 $x_1,x_{n-2}$ 处的拼接。这些原网格面仍可作为连续性检查位置。

NumPy/JAX 的局部表示中，每个非退化 knot span 只有四个活跃基函数。准备阶段用 BasisFuns 的多项式递推产生这四个基函数在局部坐标 $u=(z-\ell)/h$ 下的升幂系数，每轴每 span 保存 $4\times4$ 个数；不展开每个多维胞的 $4^D$ 个幂系数。运行时读取 $4^D$ 个局部系数向量，以 Horner 计算基函数，再沿各轴收缩。存储规模为 $O(M\prod_d n_d+16\sum_d n_d)$，求值算术规模与 $M4^D$ 相关，定位使用各轴跨度边界。

$$
B_{i,p}(z)=\frac{z-t_i}{t_{i+p}-t_i}B_{i,p-1}(z)+\frac{t_{i+p+1}-z}{t_{i+p+1}-t_{i+1}}B_{i+1,p-1}(z).
$$

理想 B-spline 的每个内部 knot 为单结点，三次 B-spline 具有 C² 拼接；张量积的同轴二阶及跨轴混合导数由同一表达式产生。局部索引的导数为零不意味着基函数权重的导数为零，局部坐标的 $1/h$ 因子必须保留。默认 polynomial 外推在表外仅选择首末 span，仍以原查询坐标计算 $u$，从而延拓首末多项式；没有 query clip、零值或零导数支路。

局部表示的 `extrapolation="linear"` 在准备阶段为每轴增加两个线性端胞，并将系数轴从 $n_d$ 扩为 $n_d+2$（两端复制相邻系数）。内部基函数和系数不变；外侧端胞的基函数只保留边界值与一阶导数。令 $\bar q=\mathrm{clip}(q,\ell,u)$、$\delta=q-\bar q$，各轴线性延拓算子的张量积为

$$
F(q)=\sum_{S\subseteq\{1,\ldots,D\}}(\partial_S f)(\bar q)\prod_{i\in S}\delta_i.
$$

每个轴在 $\partial_S$ 中至多求一次导数；多轴越界时混合项不能省略，否则边界面上的一阶导数可能不连续。局部多项式表示只用 clip 定义数学参考，运行期仍用原查询和局部基函数求值，无裁切梯度分支。域内保持 C²，跨数据边界为 C¹。`_CubicResource.coefficient_grid` 从准备后的跨度边界恢复实际系数形状，渲染不能再假定它等于原数据网格形状；原始节点、表值和默认策略的存储合同不变。

### CasADi/native 的共享 knot 精确实数图

独立局部多项式的浮点系数即使近似同一 B-spline，也不必在将 binary64 常量解释为精确实数后满足相同的端值和端斜率。CasADi/native 因而用共享 knot 的 Cox–de Boor 递推生成局部权重；`compiler/_prepare/_interpolation.py::_prepare_cubic` 保存原 knots 与 B-spline 控制系数；codegen 才将边界模式标志与 knots 拼成目标几何输入。原始数据节点、单位、not-a-knot 的内部 knots 与 B-spline 控制点不变；局部多项式表示供 NumPy/JAX 使用，两者来自同一已保存的数学准备结果。

每轴几何保存 linear 标志与完整 clamped knot 向量。`build_shared_cubic_axis` 按原查询定位右胞，选择当前 span 的六个 knots，调用 `build_cubic_recurrence` 构造的 `never_inline` 函数。这个函数以查询 $q$ 和六个 knots 为显式符号输入；即使只有一个 span，也不把 knot 常量固化到递推体内。BasisFuns 递推中的各个分母为

$$
R_{r+1}+L_{j-r}=(t_{s+r+1}-q)+(q-t_{s+1-j+r})=t_{s+r+1}-t_{s+1-j+r}>0.
$$

$1\le j\le3$、$0\le r<j$；被选 span 非退化，重复端 knots 不形成零分母。所有减法、加法与除法在符号 knot 输入的函数体内生成，CasADi 的常量折叠不能把它们替换为独立的浮点 knot 差或倒数。调用者传入原 binary64 knots，因此展开调用闭包的精确实数解释就是同一 knot 向量上的 B-spline。任意 binary64 控制点仍是这些基的常数线性组合，内部单 knots 严格 C²；非 knot 原数据节点处没有换胞。张量积、跨轴混合导数与镜像 $q\mapsto-q$ 由有限和、乘积与仿射复合保持相应连续性。这个论据涵盖实际 CasADi 图的常量折叠，不依赖独立胞端值在某个容差内接近。

linear 策略在 wrapper 中设 $t=\min(\max(q,a),b)$，同一通用递推函数同时输出 $W(t)$ 与其对查询的符号导数 $W'(t)$，再构造 $W(t)+(q-t)W'(t)$。端值、斜率和 knot 差不预算成独立浮点常量。故域外为边界切线，端点严格 C¹，内部 knots 仍 C²；张量积保留多轴同时越界时的混合项。新表示直接使用未扩展的原 B-spline 控制点，系数形状仍为原网格形状。

`build_shared_cubic_axis` 仍返回 index 与四个权重，`build_shared_cubic_prepared_interpolant` 复用局部四点张量收缩；存储与查询仍分别为 $O(M\prod_d n_d)$ 与 $O(M4^D)$。不使用全局截断幂：它虽然具有结构性 C²，但长轴的高维张量收缩会产生明显消去误差。共享递推保留局部支撑与 B-spline 的数值尺度。

构图保留 MX/SX 函数边界及 forward AD，支持嵌套 AD、序列化与 C 生成。旧 `build_cubic_axis`、`build_cubic_prepared_interpolant` 与显式旧 fused 对照入口保留原局部多项式语义；旧保存源码不因导入同名函数而变成新图。新图必须从声明重新编译。精确实数图的 C¹/C² 与浮点数值误差是两项性质，原节点、非节点、域外与所需导数仍须独立数值对照。

整数读取保留默认 AD 设置。CasADi 3.8.1 的 `is_diff_in=False` 和 `stop_diff(..., 1)` 在 SX 嵌套 AD 探针下会产生 NaN；这里不使用这些选项或 `custom_jacobian`。模板传入持久化系数，不调用独立 bspline 拟合插件，其默认表外零值不符合端片延拓合同。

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

共享准备以节点及基函数字节的 SHA-256 识别几何，另以 Block phase 内的坐标 SSA 引用决定是否复用。CasADi 每轴返回共享 knot 递推得到的 index 和四权重，消费函数按同一张量轴顺序作局部收缩。连续函数、离散函数和 flow 的 cubic 图启用公共表达式消重，使相同纯调用也能跨块合并。每次 RHS 使用当前坐标，没有运行期查询缓存；RK4 的变化坐标形成不同表达式。JAX 复用不可变的几何数组对象，使相同轴在 trace 中只有一份捕获常量身份；两个二维表由十份常量降为六份（两张系数表与两组几何数据），给 XLA 提供识别重复计算的共同输入。单纯复用数组不等于所有后端或设备获得相同的性能倍率。

native 派生图由 `codegen/casadi/native_lowering.py` 与 `native_resources.py` 构造。cubic 使用与 CasADi 相同的共享 knot 递推，原 B-spline 系数进入 64 字节对齐的连续 binary64 资源区；几何 knots 作为通用递推函数的显式输入，固定资源不作为用户可微参数。native 按 C 顺序保存控制点，从末网格轴连续读取四点再收缩其他轴。一维 linear 使用参数化原节点插值；ND linear 以 `ca.low` 右胞二分定位，再以连续动态切片读取局部节点。切片生成指针偏移，不构造逐通道索引向量，也不复制整表或捕获 `DM` 表值。多维 linear 仍显式组合各轴权重，不能用默认 ND 插值导数代替混合高阶规则。

矩阵资源的必要索引也进入只读输入。native 的稀疏消费保留紧凑系数，以固定行段和动态索引 gather/dot/scatter 完成乘法；仅直接观测矩阵时物化二维值，不能为内部乘法先展开完整矩阵。索引以 binary64 可精确表示的整数传递，构建时验证范围；不重解释浮点指针为整数指针。

两种部署 adapter 共用相同布局和计算函数。`external_npz` 随工程交付固定版本 miniz 3.1.0；C++ 流式解压到对齐缓冲，核对精确数值 NPY 头、字节长度、标准 ZIP CRC 及模型身份。`embedded` 将原始数据转为目标 ELF/COFF 对象，显式对齐、只读属性和模型唯一符号，不链接 ZIP reader。资源对象和原始数据均进入 CMake 依赖，数据改变必须重建对象及最终程序。ABI v1 使用小端 IEEE-754 binary64，其他字节序明确拒绝。

native wrapper 的求值闭包持有不可变资源所有者，batch 共用资源但保留每线程工作区；不使用可变的“当前模型表地址”全局变量。运行表由 C++ 持有。新 native bundle 恢复只解析 Python 参数/状态默认值；原始系统表通过按需诊断映射访问，不因启动 native 再长期解压一份。保存 bundle 或显式检查表时可以读取源资产。只加载当前 schema 7 / layout_version 2 的归档。

布局描述、运行 NPZ 与可重建输入分别通过 `NATIVE_RESOURCE_DESCRIPTION`、`NATIVE_RESOURCES`、`NATIVE_RESOURCE_BUILD` 进入现有 artifact 文件角色与校验。模式、ABI、布局版本和 adapter 源码参与原内容身份；system artifact 仍是数学数据的权威来源。

CasADi 的输入复制消除会生成 `arg[i] ? arg[i] : casadi_zeros`，默认零表的长度取各可空输入的最大值；虽然 C 中只写 `{0.}`，只读段仍占完整资源区的字节数。`units.py` 对资源 ABI v1 依据原 Function 的输入符号识别内部资源，通过 C AST 将其默认分支特化为直接指针，公开求值入口检查未绑定资源并返回非零状态。剩余零表只按仍需要可空语义的普通输入保留，或在无引用时删除。普通参数/状态的空指针零值语义、ABI0 与原生 CasADi 发射不变；不把零表转成 BSS，也不增加逐次资源复制或工作区。

局部及全局两套系数、跨度边界、共享几何和基函数通过原有 payload/assets 机制保存，恢复时不重新拟合。program 指纹包含准备模块和构图模块，native 指纹扫描真实 codegen 目录，C++/PX4 指纹同时覆盖资源构图源码、adapter 和 C 模板。加载不设置独立的 cubic 语义版本拒绝策略：不兼容字段或形状在消费路径自然报错；旧保存源码或函数也可能继续执行。新数学实现需从声明重新编译，直接加载旧产物不保证采用当前实现。

构造和边界定义参考 [SciPy make_interp_spline](https://docs.scipy.org/doc/scipy/reference/generated/scipy.interpolate.make_interp_spline.html) 与 [BSpline](https://docs.scipy.org/doc/scipy/reference/generated/scipy.interpolate.BSpline.html)；dot 精度参考 [JAX precision](https://docs.jax.dev/en/latest/201/precision.html)，求导组合参考 [JAX custom_jvp](https://docs.jax.dev/en/latest/_autosummary/jax.custom_jvp.html)。

### 资源分离的成本对照

复现入口 `packages/fly_ruler/benchmarks/compilation/native_resources.py` 使用公开确定性数据 `sin(grid*0.37 + channel*0.1)`，26 个节点、float64、查询 0.41。Linux x86_64 / i9-14900K / GCC 16 / CasADi 3.8.1，以 Release/O3、两任务、不启用 fast-math，交错运行各模式三个独立进程；测量期间不并行运行本任务的构建或测试。旧路径保留 C 常量，cubic 使用原 fused 内核。表内为三进程中位数，热调用各预热 10 次后记录 100 次。

| 表与模式 | C 生成（s） | C 单元编译合计（s） | 最大 C 编译进程 RSS（MiB） | C 源码（MB） | 热调用（µs） |
| --- | --: | --: | --: | --: | --: |
| linear，32,768 通道，旧常量 | 1.0326 | 1.895 | 310.4 | 21.332 | 23.26 |
| linear，external_npz | 0.0118 | 0.363 | 47.9 | 0.018 | 21.62 |
| linear，embedded | 0.0114 | 0.363 | 48.4 | 0.018 | 22.08 |
| cubic，4,096 通道，旧常量 | 0.1121 | 0.510 | 73.6 | 2.225 | 7.11 |
| cubic，external_npz | 0.0119 | 0.326 | 50.0 | 0.023 | 5.88 |
| cubic，embedded | 0.0125 | 0.334 | 49.7 | 0.023 | 5.88 |

资源分离减少了 C 文本和 C 编译成本；完整 CMake 构建仍约 4.4–4.7 s，C++ wrapper 编译占主导，不能把单个 C 编译进程的内存降幅当作整个构建的降幅。linear 的完整冷准备/构建从 5.62 s 变为外置 4.99 s、内嵌 4.59 s；初始化（含扩展导入）从 0.56 ms 变为 33.54 ms、6.20 ms。对应扩展体积为 7.34 / 0.33 / 7.09 MB，外置模式另带约 6.49 MB 压缩资源；内嵌原始资源区为 6.816 MB，只读符号按 64 字节对齐。删除备用零表避免了原先 13.90 MB 的内嵌扩展体积，不将这份空间转移成 RAM 缓冲。

当前原始系列位于同目录 `2026-10-16-native-resources-{linear,cubic}-required-input.json`，包含逐次冷构建、资源准备、对象/资源体积、初始化内存与热调用；C 编译器和链接器在轻量独立进程用 `wait4` 计量，父进程另采样阶段 RSS。`*-initial.json` 保留局部读取方式导致约两倍 linear 热耗时的结果，`*-final.json` 保留完成内核优化但尚有备用零表时的结果。原节点参数化插值及局部指针/权重收缩消除了热执行退化，必需资源输入特化进一步消除了重复零表。

## 贯穿例子：同一模型的三个交付形态

假设 plan 中有状态 `Root.airframe::position`、动力学导数和输出 `Root.airframe::speed`。以 `targets.jax` 编译时，能力矩阵先审核活根，再由 NumPy-like lowerer 选择 `jnp` 拼算子，结构模板输出 Python 模块并由 JAX runtime 承载函数。以 `NativeBatchTarget(batch_size=8)` 编译时，CasADi 根据该 plan 建立函数，再生成 batch wrapper；运行调用接受 `(8, D)` 向量。以 `CppTarget(project_name="flight_model")` 导出时，CasADi project 渲染独立工程文件，工程名只影响导出项目的命名，不把它变成 Python Backend。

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

### native 平台依赖与验证边界

公共构建入口使用 CMake 3.20+，同时启用 C 和 C++，C++ 标准为 17；Python 的 `Interpreter` 与 `Development.Module` 必须来自加载扩展的解释器，pybind11 由 Python 包定位。CasADi wheel 提供 C 生成器和所需头文件，不依赖另一份手工安装的 CasADi SDK。构建执行器由 generator 决定，Ninja 不是所有平台的强制条件。

| 平台 | 编译/链接依赖 | 固定资源与批量执行 |
| --- | --- | --- |
| Linux | GCC/G++ 或 Clang、libc 开发环境、Python 开发文件、CMake、Ninja/Make | embedded 使用对应目标的 ELF objcopy；OpenMP 对应 libgomp 或 libomp |
| Windows x64/MSVC | MSVC C/C++、Windows SDK、x64 Python 开发文件、CMake，推荐 Ninja；VsDevCmd 初始化 PATH/INCLUDE/LIB | embedded 必须生成 x64 COFF，验收显式指定 GNU objcopy；batch 使用 MSVC OpenMP |
| Windows/MinGW | 匹配 Python 架构与 ABI 的 MinGW C/C++、CMake 和生成器 | 它是另一种工具链，不能以 MinGW 编译结果代替 MSVC 验收 |
| macOS | Xcode Command Line Tools/Clang、SDK、匹配架构的 Python 开发文件、CMake 与 Ninja/Make | external_npz 使用 C++17 文件系统；embedded 当前没有 Mach-O 对象适配，不能沿用 ELF 分支；OpenMP 另配 libomp |

external_npz 的 miniz 源码随模板交付，不需要系统 zlib；embedded 则依赖目标对象格式、只读段与对齐。不要把 Windows 的 llvm-objcopy binary 输入默认行为当成 GNU COFF 输出。源码 wheel 另需 Rust/Cargo 与 maturin，已安装 wheel 后转换模型不需要 Rust。仅加载归档不调用编译工具，但需要 Python ABI、CPU/平台、C/C++ 与 OpenMP 运行库匹配，external_npz 的旁路文件也必须存在。用户安装与显式编译配置见[平台依赖](../../../guide/components/core/05-codegen.md#各平台的编译与运行依赖)。

Windows 的深层 artifact 根即使采用 v2 阶段并列布局，也可能因 CMake 额外创建 TryCompile/PDB 子路径而超过 MSVC 限制，表现为编译器探测 C1041，而非真正缺少编译器。builder 在 Windows 把已生成的完整源码复制到 `TemporaryDirectory(prefix="fr-native-")`，在其中配置和编译，扩展在临时目录回收前直接复制到调用方指定的正式模块位置；缓存发布完成后才允许 runtime 加载，`src` 不长期保存第二份扩展。Linux/macOS 仍原地构建。CMake 的输出目录使用 `${CMAKE_CURRENT_SOURCE_DIR}`，不把原 artifact 的长路径写死到临时工程；configure/build 日志始终写入正式 artifact，临时目录结束时清理，失败仍保留原源码与诊断日志。随机工作区不参与数学模型或产物身份，第二次转换仍按原 manifest 复用缓存。

### Linux Docker 中的 Windows VM 验收

Linux Docker daemon 不能直接执行 Windows Server Core 容器。`dockur/windows` 在 Linux 容器中管理 QEMU/KVM Windows VM；MSVC 与 Python 在 Windows 客体里运行，不是 Wine 或交叉编译，也不要求在客体里再安装 Docker。[dockur/windows](https://github.com/dockur/windows)

宿主需要可用的 `/dev/kvm`、`/dev/net/tun`、Docker Compose 和足够磁盘。建议 4 核、8 GiB RAM、96 GiB 虚拟磁盘。系统盘放在仓库外；Btrfs 上在创建磁盘前对空 storage 目录设置 NOCOW，避免虚拟磁盘的双层写时复制。浏览器和 RDP 端口只绑定宿主 loopback，不向局域网暴露默认安装账户。

从工作区根目录准备一个新目录，先拉取镜像并固定实际 digest：

```bash
docker pull dockurr/windows:latest
image=$(docker image inspect dockurr/windows:latest --format '{{index .RepoDigests 0}}')
mkdir -p "$HOME/flyruler-windows-native/downloads"
curl -fL https://github.com/skeeto/w64devkit/releases/download/v2.5.0/w64devkit-x64-2.5.0.7z.exe \
  -o "$HOME/flyruler-windows-native/downloads/w64devkit-x64-2.5.0.7z.exe"
python packages/fly_ruler/tests/release/prepare_msvc_vm.py \
  --output "$HOME/flyruler-windows-native/run-01" --image "$image" \
  --binutils-installer "$HOME/flyruler-windows-native/downloads/w64devkit-x64-2.5.0.7z.exe"
# 仅在 Btrfs 上、磁盘尚未创建时执行：
chattr +C "$HOME/flyruler-windows-native/run-01/storage"
docker compose -f "$HOME/flyruler-windows-native/run-01/compose.yaml" up -d
```

准备器只导出本包 Python/Rust 源码、包元数据和验收脚本；不携带 Linux `.so`、Windows `.pyd`、`.venv`、Rust target 或飞机资产。`oem/snapshot.json` 记录 Git revision、相关工作区差异清单与镜像身份；源码 ZIP 本身保留被执行的完整快照，工作区未提交时不能仅用 revision 代表该候选。输出目录已存在时拒绝覆盖。

客体不能连接 GitHub release 时，可以在宿主从 [w64devkit 官方 release](https://github.com/skeeto/w64devkit/releases/tag/v2.5.0) 下载 `w64devkit-x64-2.5.0.7z.exe`，准备时显式传 `--binutils-installer <文件>`；它随 OEM 复制到客体，而不是改用另一种编译器。已完成 MSVC/Python/Rust 安装的 VM 可运行 `install.ps1 -PythonVersion 3.12.10 -RustToolchain 1.97.1 -W64devkitVersion 2.5.0 -Phase native-tools -W64devkitInstaller <客体安装器路径>`，只续装 objcopy、CMake/Ninja/maturin，再继续 wheel 阶段。原始失败日志应保留。

在 `http://127.0.0.1:8006` 查看安装。dockur 把 OEM 文件复制到 `C:\OEM`，运行 install.bat；vm-bootstrap.ps1 将源码解压到 Windows 本地 `C:\src`，复用 install.ps1 安装工具链，调用 entrypoint.cmd/build.ps1 构建并安装当前源码 wheel，再运行 acceptance.py。主要构建在客体本地磁盘进行，`/shared` 只用于交换证据；从 Windows 对应 `\\host.lan\Data`。

镜像和工具链安装阶段需要网络；验收直接执行已有本地工具，不在计算时下载依赖。宿主检查 `exchange/report/vm-status.json` 及 `native/report.json`，并保留 bootstrap、工具安装、wheel 与每组 CMake 日志。失败状态保留阶段和错误，VM/磁盘不自动删除；只有客体中的真实 MSVC 编译及数值/恢复断言通过才计为验收。

Windows 会锁定已加载的 `.pyd`。acceptance.py 对每个目标先启动生产子进程，完成编译、数值对拍、保存和搬迁；生产子进程退出后，父进程删除原缓存，再启动恢复探针。删除必须成功，不能用忽略 PermissionError 或仅删除 Python 模型引用代替这一进程边界。external_npz 还在探针退出后检查缺失资源的失败路径。资源 adapter 在包含 windows.h 前设置 NOMINMAX，避免系统 min/max 宏污染 C++ 标准库调用。

```bash
docker compose -f "$HOME/flyruler-windows-native/run-01/compose.yaml" logs \
  > "$HOME/flyruler-windows-native/run-01/docker.log"
docker compose -f "$HOME/flyruler-windows-native/run-01/compose.yaml" stop
# 恢复同一系统盘，不重新安装：
docker compose -f "$HOME/flyruler-windows-native/run-01/compose.yaml" start
```

不要删除 storage 或执行带卷清理的命令来重试编译。修复后在 Windows 中把新源码复制到新的候选目录，重新构建 wheel、使用新的验收输出目录；保留失败候选的日志与源码快照。现有归档恢复测试使用带空格的目录和新 Python 进程，不依赖原缓存或已加载 DLL。

在 Windows 开发者命令行复验新候选时，使用 `powershell -NoProfile -ExecutionPolicy Bypass -File C:\validation\build.ps1 -SourceDirectory C:\src-next -WheelDirectory C:\wheels-next`，再运行 `python C:\validation\acceptance.py --output C:\report-next` 和 `python C:\validation\state_space_acceptance.py --output C:\state-next`。build.ps1 会强制安装本次源码 wheel，避免同版本号导致 pip 继续保留旧代码；完整 Python 依赖清单写入 requirements-resolved.txt。四个资源组合还覆盖纯 observe 输出，保持与连续输出的参考值一致。

宿主直接更新 exchange 后，Windows 的 SMB lease 可能仍显示旧文件或旧目录清单。交付新的候选文件后、客体开始读取前，可用 `docker compose -f <compose.yaml> exec -T windows smbcontrol smbd close-share Data` 断开这一个共享连接，让客体重新读取；不要在 wheel 正在读取共享输入时断开。需要频繁交换修复脚本时，在本次容器的 Samba 配置关闭 `smb2 leases`、`oplocks` 和 `level2 oplocks` 后 reload-config；该设置只影响共享文件缓存，不改变 Windows 编译器或测试结果。源码应先复制到客体本地再执行构建。

### 长路径、新进程缓存与归档恢复

在真实 Windows x64 的 CPython 3.13 开发者环境中运行：

```powershell
$env:FLYRULER_COFF_OBJCOPY = "C:\binutils\w64devkit\bin\objcopy.exe"
python packages/fly_ruler/tests/release/windows_msvc/long_paths.py --output C:/im225-report
```

脚本不修改注册表，报告记录 `LongPathsEnabled` 原值；验收未开启长路径策略的场景应在专用 VM 中准备策略为 0，再启动新的 Python 进程。工具安装脚本也不再主动开启该策略。不要用宿主 Linux 的 platform mock 代替这项测试。

公开小模型包含稀疏矩阵表与可变参数；external_npz、embedded 和 batch 分别运行独立的 cold、reuse、readonly、load 子进程，四步推进和端点 observe 与 CasADi 对拍。长根包含空格、中文及相对段；新布局模块与搬迁后的 bundle 模块都须超过 260 字符。报告记录 configure/build 命令，检查编译临时目录已删除、`src` 不保留 `.pyd`，并拒绝缓存/归档加载期间的 CMake configure/build。搬迁后原缓存位置不可用，外置模式实际读取 NPZ。完整记录保存在 `report.json` 和每个子进程的 JSON/日志中。

### 用 Windows 容器验收 MSVC native

在工作区根目录、连接 Windows Docker daemon 的 context 中运行：

```powershell
python packages/fly_ruler/tests/release/verify_msvc.py --output results-msvc
```

包内等价入口为 `just test-msvc-docker`。输出目录必须是新目录，避免覆盖已有证据。Linux 客户端也可以连接远端 Windows context；Linux daemon 会在构建前报错。Windows base 默认采用 Server Core 2022 的 .NET Framework 4.8 镜像；宿主/基础镜像不兼容时通过 `--isolation hyperv`，或用 `--base-image` 指定与宿主匹配的 Windows .NET Framework 镜像。[微软容器安装说明](https://learn.microsoft.com/en-us/visualstudio/install/build-tools-container?view=visualstudio)

镜像先安装 MSVC Build Tools 17.x、Windows SDK、Python、Rust、CMake/Ninja，直接从当前包源码构建并安装 wheel；默认 Python 3.12.10、Rust 1.97.1 和 w64devkit 2.5.0，Dockerfile 的 build arguments 可调整工具版本。MSVC 编译 C/C++，w64devkit 只提供输出 COFF 的 GNU objcopy，不将其 GCC 放入 PATH。不能用只支持 binary→ELF 的 llvm-objcopy 代替这个适配器。

构建 context 仅为 `packages/fly_ruler`，Dockerfile 与专用 ignore 清单只复制 wheel 所需的 Python/Rust 源码及验收脚本，排除宿主 `.so/.pyd` 和 Rust target；不挂载工作区，不包含飞机模型资产。镜像构建阶段需要网络；运行阶段使用 `--network none`，不现场下载构建依赖。

验收模型同时包含 linear 多通道表、cubic 稀疏矩阵表、固定稀疏矩阵、状态及可变参数。四个目标组合（scalar/batch × external_npz/embedded）都要求 C 和 CXX 的实际 CMake 编译器身份为 MSVC，对拍连续、离散、约束及零/非零时长 flow。保存 bundle 后搬至带空格的目录，删除原缓存，在新 Python 进程加载并再次求值；外置资源缺失必须失败，内嵌不依赖旁路 NPZ/BIN。

输出包含 `image-build.log`、`acceptance.log`、`report.json`、解析后的依赖清单、每个目标的真实配置/构建日志及搬迁 bundle。成功后移除本次容器；失败时保留它并打印容器名，以便检查。只有报告的四个组合全部通过才打印成功。

## 相关页面

- [编译与计划](../core/03-compile-plan.md)：lowering 的输入 plan 从何而来
- [后端与代码生成](../core/04-backends-codegen.md)：后端入口和扩展清单
- [运行时 ABI](10-runtime-abi.md)：生成函数的数组输入输出约定
- [产物生命周期](11-artifact-lifecycle.md)：生成物如何寻址和加载
- [代码生成教程](../../../guide/components/core/05-codegen.md)：用户侧目标选择与导出

## 线程作用域的 subnormal 策略

`targets.DenormalMode` 是目标执行语义，不是数学算子或构建优化选项。native scalar、batch 与独立 C++ 共同包含 `templates/runtime/denormal_mode.hpp.jinja2`，由 `DenormalPolicy<Mode>` 在数值入口边界管理浮点环境。`inherit` 用编译期分支消除寄存器读取和写入；`flush_to_zero` 先检查能力，再产生不可复制的 RAII scope。

x86_64 适配器通过 FXSAVE 的 `MXCSR_MASK` 检查 FTZ（bit 15）和 DAZ（bit 6）是否均可写；零 mask 按架构规定使用不含 DAZ 的 `0xffbf`，因此拒绝该策略。scope 只保存这两个位，进入时启用两位，退出时把保存值合并回**当前** MXCSR；不恢复整份旧寄存器，避免清除本次数值计算产生的 sticky 异常标志。舍入方式、异常屏蔽和其他控制位不属于 scope 的所有权。实现不管理 x87 或 GPU 环境，不改变调用者的异常屏蔽规则；异常未屏蔽时仍由宿主处理硬件陷阱。

native 的 continuous、constrain、observe、discrete 和 flow 包装层都使用该边界。能力检查在进入 OpenMP team 前完成；原来的 parallel-for 拆为 parallel 区域与内部 for，每个实际 worker 在处理各行之前创建一次不抛异常的 scope。预先存在的 worker 可以具有不同浮点环境，不能仅设置调用线程或依赖创建时继承。每个 worker 结束时恢复自己的模式；无 OpenMP 的相同代码路径作用于调用线程。PyInit 只验证能力，不改变线程模式。独立 C++ 的 continuous、constrain、observe、discrete 方法使用相同 guard，各实例保留独立工作区。

所选模式进入 native/project 内容身份、model_info、manifest 和 bundle；缓存不能跨模式复用 wrapper。没有持久缓存时，保存操作从随运行时保留的 model_info 取得模式。load 将归档模式与请求 target 比较，不一致时报错；缺失 denormal_mode 的 native 归档拒绝加载。数学 program 与资源 ABI 不因模式变化而改变，external_npz 与 embedded 复用原路径；PX4 在 target 校验阶段拒绝非默认策略。

测试入口是 `tests/core/test_denormal_mode.py`：硬件参考对拍全部入口，检查已经创建的 OpenMP 线程池、嵌套、异常退出、sticky 标志、舍入、多宿主线程、资源部署与新进程归档恢复；独立 C++ 消费者实际构建并由两个线程调用。`examples/core/subnormal.py` 用固定种子合成稳定衰减与稠密观测、极端缩放、下溢、负零、clip 和普通平方，隔离进程记录其他后端结果；计时是独立运行的测量，不设易抖的回归速度阈值。
