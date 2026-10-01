# Compiler 与 Codegen 开发者指南

本文解释 `fly_ruler_core` 从 Rust `SystemIR` 到可执行后端、再到 native/C++/PX4 产物的完整数据流。目标是让维护者能够根据错误发生的阶段快速定位代码，而不是把所有生成问题都归入一个模糊的 “codegen”。

## 1. 两个编译阶段

```text
SystemIR
  │
  ├─ Rust check / materialize / route / layout / schedule
  ▼
PyCompiledPlan
  │
  ├─ codegen/python/generator.py
  ├─ codegen/python/{numpy,casadi}_lowering.py
  └─ codegen/python/templates/
  ▼
NumPy / CasADi / JAX CompiledModel
  │
  └─ 仅 CasADi CompiledModel 可进入第二阶段
       ├─ codegen/casadi/native.py  → CasADi C + pybind11 wrapper
       ├─ codegen/casadi/project.py → C++ / PX4 source project
       └─ codegen/casadi/builder.py → CMake native build
```

第一阶段由 `Compiler` 管理，结果始终是一个具有相同 `x/xd/u/p/y/effects` 布局和调用接口的 `CompiledModel`。第二阶段由独立的 `codegen()` 管理，因为 batch、线程、CMake 与 PX4 module 名称不是 NumPy/JAX backend 编译选项，不应进入 `CompilerSpec`。

两个阶段共享 `progress.py` 中的事件模型，但不直接互相调用。`CompilerSpec.verbosity` 控制第一阶段，三个 target-specific codegen spec 的 `verbosity` 控制第二阶段；默认均为 `quiet`。所有 spec 的 `color=True` 默认启用 Rich renderer，Rich 只对真实终端输出 ANSI，`color=False` 则完全绕过 Rich 并使用纯文本。数值/compiler 模块只向 `_CompilationReporter` 上报 typed event，不能散落 `print()`。终端渲染写入 stderr，结构化 `CompilationReport` 则分别附着到 `CompiledModel.compilation_report` 或 `CodegenProject.compilation_report`。

## 2. Rust Plan 是结构事实源

Rust compiler 决定以下信息：

- Block 的 Phase 1/Phase 2 执行顺序。
- 所有物理 signal 的绝对 path。
- `x/xdot/xd/u/p/y/effects` 的 flat slice 和原始 shape。
- SO3 storage/tangent segment 及 Quaternion/RotationMatrix representation。
- 每个 Block 的 typed expression tree。
- resource metadata 与 parameter default payload reference。

Python codegen 不重新推导 shape，不重新排序 Block，也不猜测连接。发现 plan metadata 与 expression metadata 不一致时应在 Rust checker 或 capability validation 阶段失败，而不是生成一个“尽量能跑”的 Scalar fallback。

## 3. Python backend codegen

### 3.1 模块职责

```text
codegen/python/
  generator.py          结构生成：layout、Block、system、积分器和 SO3
  expression_program.py Block phase expression trees → stable SSA program
  numpy_lowering.py     NumPy/JAX expression node → source expression
  casadi_lowering.py    CasADi expression node → source expression
  resources.py          payload/resource → template context
  templates/            生成模块的结构模板
```

`PythonModuleGenerator` 使用显式 `PythonBackend` 枚举选择 lowerer，不通过 subclass hook 改写行为。NumPy 与 JAX 的操作名称和数组语义高度一致，因此共用一个 lowerer，并仅对 `.at`、`stop_gradient` 和 STE 做显式 JAX 分支。CasADi 的矩阵 storage、concat、reduction 和符号条件语义不同，因此拥有独立 lowerer。

### 3.2 expression lowering 边界

lowerer 是完整的 backend source dialect 边界，不仅把 typed `PyExprNode` 转换为 Python source expression，也负责 literal、zero array、scalar array、reshape、flatten、concatenate、module import 和 SO3 模板所需函数名。结构生成器只描述“这里需要一个 row-major reshape/concat”，不能自行拼接 `np.*`、`jnp.*` 或 `ca.*`，也不能把 generator helper 作为 callback 反向注入 lowerer。例如：

```text
ExprNode(op="solve", args=[A, b])
  ├─ NumPy → np.linalg.solve(A, b)
  ├─ JAX   → jnp.linalg.solve(A, b)
  └─ CasADi→ ca.solve(A, b)
```

`getitem` 与 `get_at` 是不同语义。`getitem` 携带编译期 `Integer/Slice` typed index，`M[1, 2]` 生成真正的二维标量索引；`get_at` 用于运行时 gather。不要再把 `(1, 2)` 编码成数组 literal，否则 NumPy/JAX 会执行高级索引并改变输出 shape。

FlyRuler 的 `Scalar` 与声明的 `(1,)` 信号共享一个 storage 元素。`matmul` 在这一处线性代数边界把 Scalar 恢复为长度 1 的向量，因此 `B(m,1) @ u(1)` 合法；NumPy/JAX lowering 会先显式 reshape 为一维数组，CasADi 的 `1×1` storage 则可直接参与 `mtimes`。这条规则不改变普通 scalar broadcast，也不允许 scalar 冒充长度大于 1 的向量。

### 3.3 Block-local expression program

Rust `BlockProgram` 为每个 output、dynamics、constraint、next-state 和 effect root 保存完整 typed expression tree。如果 generator 分别递归 lower 每个 root，共享的 air-data、table lookup、force/moment 项会在源码中被重复展开；JAX trace 看到的也是重复计算，而不是 authoring 时共享的 Python `Signal` 对象。

`expression_program.py` 因此把同一 Block、同一 phase 或 execution slice 的全部 roots 一次转换成拓扑有序 SSA。遍历时 `expr_id` 只用于跳过同一持久树中已经访问的节点；真正的 CSE identity 是忽略会话 ID 的稳定 SHA-256 semantic fingerprint。fingerprint 包含 operation、shape、dtype、有序 positional args、排序后的 kwargs、完整 signal/resource path、typed index 和 literal value。两个独立 builder 会话构造出的相同数学表达式因此生成同一临时变量，而 path、shape 或 dtype 不同的表达式不能误合并。

临时变量按稳定的后序拓扑编号，例如 `_e0042_sqrt`。每个 assignment 只 lower 一次，result root 只引用临时变量，不重新内联整棵树。CSE 边界刻意限制在一个 Block 的一个执行变体内：它不跨 Block、不跨 phase、不改变浮点结合顺序，也不建立全局 IR DAG。`lower_program()` 是 expression program 到 backend source 的唯一入口；generator 只把返回的 assignments/results 放入模板。

### 3.4 Dependency-sliced kernels

普通 block schedule 只回答执行顺序，不能说明 RK stage 是否真的需要 telemetry、sensor output 或 effect。Rust `compiler/execution_slice.rs` 从 dynamics、next-state、constraint 和 root observation/effect roots 反向遍历 expression signal references，再沿已经物化的 input routing 找到 producer output，生成保持原 schedule 顺序的四个 typed slice：dynamics、transition、constraint 和 observation。compiled plan schema 包含这些 slices，旧 artifact 会明确失效。

生成模块保留完整 `continuous_fn` 公共语义，同时提供三个内部 kernel：`_dynamics_fn` 只计算 `xdot` 的依赖闭包，`constrain_fn` 只重放约束及其路由祖先，`_finalize_fn` 合并 transition 与 observation slice 并在离散步末尾计算一次 `xd_next/y/effects`。固定 Butcher tableau 的每个 RK stage 调用 `_dynamics_fn`，不会计算根 `y`、effects 或纯 observation Block。每个 slice 的 Block 变体继续使用独立 block-local SSA，因此 slicing 不会退回表达式树重复展开。

### 3.5 Compact resource interpolation

CasADi 继续使用原生 interpolant。NumPy/JAX multilinear resource 在模块初始化时生成静态 corner-bit matrix；运行时每个轴只计算一次 cell index 和 fraction，通过 advanced indexing 一次 gather 全部 corners，再用向量化权重乘积求和。它保留 `searchsorted(..., side="right")`、cell clip、最近 cell 线性外推和 row-major vector-output 顺序，但不再让 Jinja2 展开 `2**ndim` 个 corner 表达式。相同 resource 与相同 coordinates 的调用还会由所在 Block expression program 合并为一次查询。

### 3.6 backend capability validation

`codegen/capabilities.py` 在渲染 source 之前遍历所有 Block program。每个 Rust registry operation 必须在 capability matrix 中被明确审查，未知操作不会通过拼接 `np.<name>` 或 `ca.<name>` 尝试运行。

不支持的操作抛出 `BackendCapabilityError`，错误包含 backend、operation、完整 expression path 和原因。当前重要限制包括：

- `fr.math.split()` 在 authoring 阶段静态展开为多个 typed `getitem` slice；它不是持久 IR operation，也不要求 backend 实现多输出 lowering。
- `custom_call` 不能持久化 Python callable，当前三个 backend 都不支持。
- CasADi SX 不支持 `argmax/argmin`、`update_at/add_at`、`stop_gradient/ste` 与 NumPy banker rounding。
- CasADi `norm` 仅支持 1、2 和 Frobenius order。
- CasADi `max_reduce/min_reduce` 仅支持全局 reduction。

### 3.7 row-major 与 CasADi column-major

FlyRuler 的公共 flat vector 采用 NumPy row-major 顺序。例如矩阵 `[[a,b],[c,d]]` 在 `u/y/p` 中是 `[a,b,c,d]`。CasADi `vec()` 按 column-major 返回 `[a,c,b,d]`，所以 codegen 必须在边界显式转置：

```python
# matrix → FlyRuler flat row-major
ca.vec(matrix.T)

# FlyRuler flat row-major → matrix
ca.reshape(flat, cols, rows).T
```

此转换只发生在 pack/unpack 和显式 reshape/flatten 边界。CasADi Block 内部继续使用自然矩阵表达，native/C++ wrapper 不应再次变换 buffer。

这些边界转换也由 lowerer 生成。`PythonModuleGenerator` 知道输出的 path、shape 和 flat slice，但不知道 CasADi 应使用 `ca.vec(matrix.T)`、NumPy 应使用 `np.asarray(...).reshape(-1)`。这样 row-major 规则只有一个实现位置，expression reshape、公共向量 pack 和 SO3 matrix storage 不会各自维护一份字符串逻辑。

### 3.8 结构模板

模板按运行阶段组织：

- `module.py.jinja2`：唯一顶层模块结构，按 imports、dimensions/defaults、resource、pack/unpack、Block、SO3、system、discrete 顺序组装各段。
- `resource_init.jinja2`：构造 backend resource interpolator。
- `unpack_pack.jinja2`：flat vector 与 path-keyed signal bus 转换。
- `block_functions.jinja2`：每个 Block 的 Phase 1/Phase 2 计算。
- `system_functions.jinja2`：路由、系统调度、输出和 constraint assembly。
- `discrete_fn.jinja2`：固定 Butcher tableau 单步积分。
- `so3_*.jinja2`：只在 plan 包含 SO3 segment 时生成所需 helper。

模板只消费 `dict[str, object]` 形式的简单 typed context。`PythonModuleGenerator._render_source()` 先独立准备每个运行阶段，再一次性渲染 `module.py.jinja2`；模板不重新查询 plan，Python 也不再手写另一份顶层模块结构。Block、system 与积分器 emitter 是较大的阶段边界，不应再拆成只调用一次的模板包装函数。lowerer 不渲染模块或读取 plan；generator 不实现 backend 数组 helper。未使用的 SO3/resource/mutable-indexing helper 不会进入 context，也不会进入最终 source。

### 3.9 System 级 Jacobian kernel

`fr.jacobian(output=..., wrt=...)` 不是普通 `fr.math` operation。请求在 authoring 阶段以 `JacobianRequestIr` 附着到 synthetic `Jacobian` Block；完整递归 SystemIR 建立后，`compiler/jacobian.rs` 从 output 反向解析 subsystem proxy、connection 与 Block output expression，并把 wrt 作为微分 cut point。其它 leaf 变成该 synthetic Block 的显式输入，所以普通 topology/scheduler 能看到 operating-point 依赖并正确报告反馈代数环。

`JacobianPlan` 保存展开后的 typed expression、公开 output/wrt metadata 与稳定 leaf mapping。`PythonModuleGenerator` 将该 expression 交给现有 block-local SSA lowering，但由独立 `jacobian_functions.jinja2` 建立微分变量：JAX 对局部 closure 使用 `jax.jacfwd`，CasADi 对独立 SX symbol 使用 `ca.jacobian`。SO3 wrt 先应用右 retraction，SO3 output 再把 ambient differential 投影到右平凡化 3 维切空间。NumPy 在源码渲染前抛出 `BackendCapabilityError`，不提供有限差分 fallback。

查询可能使用 subsystem 的公开 input/output。对于嵌套 system 内声明的查询，依赖展开遇到该 system 的公开 input 时必须停止：它可以知道 input 在父系统中的真实生产者以完成全局依赖判断，但 materialized Jacobian leaf 只能连接同一父级中的本地 input proxy，不能再次解析并直连父级或 sibling Block。`wrt` 若是内部 Block input，则保留其表达式身份作为微分坐标，同时仅把数值端口路由到本地 input proxy；对 output proxy 则把内部 producer 识别为同一微分坐标，但 synthetic Block 的 topology connection 仍连接公开 proxy。这个“分析可见全局依赖、物理连接服从局部边界”的区分是层级组合正确性的关键不变量。

## 4. Artifact 恢复

内部 `_ArtifactStore` 使用 system、plan、backend 三层 content key。schema v2 manifest 统一为 `schema_version/kind/key/metadata/dependencies/files`；backend 只直接依赖 plan，plan 再依赖 system。backend artifact 保存生成 source 和 layout Markdown；system 保存唯一的 payload assets；CasADi backend 额外保存 `continuous/constrain/discrete` 三个序列化 Function。公开 `Artifact` 在递归校验后合并所有依赖文件角色，因此用户无需解析 manifest。

冷编译流程：

1. canonical SystemIR 与 payload checksum 产生 system key。
2. Rust extension fingerprint 与 plan schema 产生 plan key。
3. backend、积分器、library version、generator/template fingerprint 产生 backend key。
4. generator 渲染 source 并执行得到 `GeneratedModule`。
5. 内部 ArtifactStore 按 system → plan → backend 顺序发布文件与 manifest。

热恢复流程直接读取 plan 与 backend source，再调用 `PythonModuleGenerator.restore()` 执行持久 source。CasADi 二次 codegen 从 backend artifact 加载序列化 Function，不应重新构造大型 GTM 符号图。

## 5. CasADi 二次 codegen

### 5.1 目录职责

```text
codegen/casadi/
  spec.py       三种 target-specific public spec
  api.py        backend 边界校验与 target dispatch
  functions.py  标准 CasADi Function 的创建/保存/加载边界
  native.py     native source、cache、manifest 恢复与 runtime 包装
  builder.py    CMake configure/build 进程边界
  project.py    C++/PX4 source、cache、manifest 与用户目录导出
  templates/    native/C++/PX4 Jinja2 模板
```

`spec.py` 不建立含大量可选字段的基类。`NativeCodegenSpec` 只包含 batch/thread/build/cache；C++ 与 PX4 spec 只包含输出目录和工程名称。三个 spec 仅共享同名、同语义的 `verbosity` 字段，而不为此建立配置继承树。这样非法编译组合无法被表达，也不会让 `CompilerSpec` 携带其它 backend 无法使用的字段。

`api.py` 不编译、不管理文件，也不恢复 artifact。它只确认输入确实是 CasADi CompiledModel，再按照具体 spec 类型调用 `codegen_native()` 或 `codegen_project()`。一个 target 的冷生成、热恢复和产物布局放在同一个实现文件中，读者可以沿函数从 key 计算一直读到最终返回值，不需要追踪 target class、cache mixin 或一次性 wrapper。

### 5.2 标准 Function ABI

`functions.py` 从 CasADi CompiledModel 固化三个接口：

```text
continuous_fn(t, x, xd, u, p) -> xdot, xd_next, y, effects
constrain_fn(t, x, xd, u, p)  -> x_constrained
discrete_fn(t, x, xd, u, p)   -> x_next, xd_next, y_next, effects_next
```

`discrete_fn` 返回 step 后重新计算的 `y/effects`。所有 C/C++ target 都使用这三个 Function，不能在 wrapper 中复制积分或约束逻辑。

三个 Function 的每个输出都在该边界显式 `ca.densify()`。FlyRuler ABI 以完整 `n_x/n_xdot/n_xd/n_u/n_p/n_y/n_e` dense flat vector 定义，其中 `n_e` 是 effects 向量长度；若保留 CasADi structural sparsity，生成 C 只会向 result pointer 写入 nonzero storage，后续 layout slice 将发生错位。sparsity 只能作为 Function 内部优化，不能泄漏到 native/C++/PX4 buffer ABI。生成 Python 源码使用 `_N_E`，native/C++/PX4 使用 `N_E`，二者都从同一个 compiled `effect_plan.total_size` 产生。

### 5.3 CasADi workspace

CasADi C API 为每个 Function 报告指针 workspace `sz_arg/sz_res`、整数 workspace `iw` 和浮点 workspace `w`。`sz_arg/sz_res` 可能大于 Function 的公开 input/output 数量，因为生成的 C 会把额外指针槽用于调用内部 interpolant、Jacobian 等子函数；wrapper 若只分配五个公开输入和四个公开输出指针，即使数值偶尔正常也已经发生栈越界。native wrapper 因此按 `*_work()` 返回值为每个 worker 预分配完整的 `arg/res/iw/w` 和独立 CasADi memory slot，热路径只填写公开指针，不创建容器或分配堆内存。

### 5.4 native cache 顺序

native key 包含 CasADi backend key、batch/thread/build 配置、Python ABI、平台、CasADi/pybind11/toolchain version 与全部实现模板 fingerprint。`native.py` 必须先查询 native manifest，再加载 CasADi Function 或生成 C；否则 warm cache 仍会支付最昂贵的符号构图成本。`project.py` 使用相同原则：命中 content-addressed project 后只把不可变 cache tree 复制到用户指定的可编辑目录。

### 5.5 进度、外部输出与失败诊断

`_CompilationReporter` 是 Compiler 和 CasADi codegen 的唯一进度边界。事件记录 stage、status、elapsed time、message 和 scalar details；耗时使用 `perf_counter()`，只描述当前进程观察到的 wall time，不进入 system/plan/backend/native content key，也不序列化到 compiled plan。

native builder 在 `quiet/summary/detailed` 下把 CMake stdout/stderr 只写入 `configure.log` 与 `build.log`；`debug` 使用同一个 pipe 同时写日志并逐行镜像到 reporter stream，不能启动第二次命令或维护另一份输出。命令失败时 builder 报告阶段、日志路径和最后 20 行，再抛出 `CalledProcessError`；`native.py` 随后把完整 source/build/log tree 移入 `failed/<native-key>`。因此用户在终端获得立即诊断，artifact 目录仍保存可复现的全部证据。

verbosity 语义固定如下：

- `quiet`：不渲染终端，但仍构造 `CompilationReport`。
- `summary`：显示 cache hit/miss、失败和总计。
- `detailed`：增加 lock、Rust、backend、CasADi、artifact、CMake 与 export 阶段耗时和统计。
- `debug`：增加 content key、lock path、外部命令和 CMake 实时输出。

## 6. 如何定位问题

| 现象 | 首先检查 |
|---|---|
| `n_y` 或 slice size 错误 | Rust `ir/metadata.rs` 与 layout |
| Block 执行顺序或连接错误 | Rust route/schedule 与 `system_functions` context |
| 单个操作 backend 数值错误 | 对应 expression lowerer 与 capability matrix |
| 只有 CasADi matrix 顺序错误 | row-major pack/unpack、reshape、flatten |
| warm compile 仍很慢 | artifact key、manifest 命中顺序、CasADi Function 恢复 |
| native 数值与 CasADi 不同 | Function ABI、wrapper buffer/workspace，不要修改模型 IR |
| PX4/C++ 无法构建 | project template、vendored CasADi headers、目标 toolchain |

## 7. 修改要求

- 新 operation 必须同时增加 Rust metadata inference、capability 声明和三 backend 端到端测试。
- 结构模板变化必须验证 NumPy、CasADi、JAX，并使 backend fingerprint 失效。
- CasADi-supported operation 还必须通过 native 合并模型回归。
- 生成 source 是 artifact，不手工编辑；修改 generator/lowerer/template 后重新编译。
- 一次性直线逻辑直接写在所属阶段；只有 expression lowering、artifact 恢复、进程边界或复杂 template context 才保留独立函数。
