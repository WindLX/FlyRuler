# Codegen 架构

FlyRuler 把编译分成两个公开阶段：`Compiler` 将 SystemIR 编译为 NumPy、CasADi 或 JAX `CompiledModel`；独立 `fly_ruler_core.codegen.codegen()` 将 CasADi `CompiledModel` 二次编译为 native Python module、通用 C++ project 或 PX4 external module。这样 `CompilerSpec` 保持 backend 无关，CMake、batch、线程与工程名称不会污染 NumPy/JAX 配置。

## 数据流

```text
@fr.system / @fr.block
        │
        ▼
Rust SystemIR → validate → materialize → route → layout → schedule
        │
        ▼
PyCompiledPlan
        │
        ├─ PythonModuleGenerator(NUMPY)  → NumPy CompiledModel
        ├─ PythonModuleGenerator(JAX)    → JAX CompiledModel
        └─ PythonModuleGenerator(CASADI) → CasADi CompiledModel
                                              │
                                              └─ codegen(...)
                                                   ├─ native Python
                                                   ├─ C++ project
                                                   └─ PX4 module
```

Rust plan 是结构事实源：signal path、flat slice、shape、SO3 representation、Block phase 和执行顺序都不由 Python 重新推导。Python generator 只把 plan 转换为 typed template context，并把 expression node 交给对应 lowerer。

## Python backend 模块

```text
fly_ruler_core/codegen/python/
├── generator.py          # layout、Block、system、积分器、SO3
├── expression_program.py # Block-local stable SSA/CSE
├── numpy_lowering.py     # NumPy/JAX expression lowering
├── casadi_lowering.py    # CasADi expression lowering
├── resources.py          # resource/payload template context
└── templates/            # 生成模块结构
```

`PythonModuleGenerator` 使用 `PythonBackend` 枚举选择 lowerer，不使用多重继承或 backend hook class。NumPy/JAX 共用一个 lowerer，是因为绝大多数数组 API 和 row-major 语义一致；JAX 的 `.at`、`stop_gradient` 和 STE 保留显式分支。CasADi 独立 lowering，因为它使用 column-major matrix storage、`vertcat/horzcat`、`if_else` 和不同 reduction API。

### Expression lowering

lowerer 是完整的 backend source dialect 边界。除了从 typed IR 生成 operation expression，它也负责 literal、zero array、reshape、flatten、concatenate、module import 和 SO3 模板使用的 backend 函数名。结构生成器只提供 plan 已确定的 shape、slice 与语义意图，不能自行拼接 `np.*`、`jnp.*` 或 `ca.*`，也不能把 generator helper 作为 callback 反向注入 lowerer。例如动态线性求解：

| Backend | 生成表达式               |
| ------- | ------------------------ |
| NumPy   | `np.linalg.solve(A, b)`  |
| JAX     | `jnp.linalg.solve(A, b)` |
| CasADi  | `ca.solve(A, b)`         |

Hadamard 不是 backend 函数名：NumPy/JAX 生成 `a * b`，CasADi 生成 `ca.times(a, b)`。二维普通索引使用 typed `Integer/Slice`，因此 `M[1,2]` 是标量索引；运行时动态 gather 使用独立 `get_at` operation。

FlyRuler 的 `Scalar` 与声明的 `(1,)` 信号共享一个 storage 元素。`matmul` 在这一处线性代数边界把 Scalar 恢复为长度 1 的向量，因此 `B(m,1) @ u(1)` 合法；NumPy/JAX lowering 会先显式 reshape 为一维数组，CasADi 的 `1×1` storage 则可直接参与 `mtimes`。这条规则不改变普通 scalar broadcast，也不允许 scalar 冒充长度大于 1 的向量。

### Block-local SSA 与稳定 CSE

Rust `BlockProgram` 的每个 result root 都保存完整 typed expression tree。若逐 root 递归 lower，共享的 air-data、lookup、force/moment 表达式会重复进入生成源码和 JAX trace。FlyRuler 现在把同一 Block、同一 phase 或 execution slice 的全部 roots 转为一个拓扑有序 SSA program：`expr_id` 只用于避免重复遍历，实际 CSE 使用忽略会话 ID 的稳定 semantic fingerprint。fingerprint 包含 operation、shape、dtype、args/kwargs、完整 signal/resource path、typed index 和 literal，因此独立 builder/cold-warm artifact 生成一致源码，不同 path 或 metadata 不会误合并。

临时变量按稳定拓扑顺序命名为 `_eNNNN_operation`。assignment 计算表达式一次，output/dynamics/effect 只引用临时变量。CSE 不跨 Block、subsystem、phase 或 slice，也不改变用户表达式的结合顺序；它是生成阶段的局部程序化表示，不是全局 IR DAG。

### Dependency-sliced execution kernels

Rust compiled plan 从 dynamics、transition、constraint、root output 与 effect roots 反向沿 signal references 和物理 routing 构造四个 schedule-preserving slice。公共 `continuous_fn` 保持完整返回值；RK stage 内部调用 `_dynamics_fn`，只计算 `xdot` 依赖；`constrain_fn` 只重放约束祖先；离散步末尾 `_finalize_fn` 合并 transition/observation slice，一次返回 `xd_next/y/effects`。因此纯 telemetry、sensor/debug Block 不会在 RK4 的四个 stage 重复执行，嵌套 plant-controller-plant 的 constraint route 仍由同一 Rust routing closure 保证。

### NumPy/JAX resource kernel

NumPy/JAX multilinear interpolator 使用静态 corner-bit matrix、一次 advanced gather 和向量化权重乘积，不再由模板展开 `2**ndim` 个 corner 累加项。每个轴仍使用 `searchsorted(side="right")`、cell clip 和最近 cell 线性外推；payload 与 vector output 保持 row-major。CasADi 保持原生 interpolant。若同一 Block 以相同 coordinates 查询同一 resource，block-local SSA 只保留一次调用。

### Capability validation

`codegen/capabilities.py` 在 source 渲染前遍历全部 Block program。新增 Rust operation 必须明确进入 capability matrix；不能通过拼接 `np.<operation>` 或 `ca.<operation>` 试运行。失败抛出 `BackendCapabilityError`，包含 backend、operation、完整 expression path 和原因。

当前 CasADi SX 明确不支持 `round`、`argmax/argmin`、`update_at/add_at` 和 `stop_gradient/ste`；`norm` 只支持 1、2、Frobenius，`max_reduce/min_reduce` 只支持全局 reduction。`custom_call` 因 IR 持久化语义不成立而在所有 backend 声明期拒绝。`split` 不进入 capability matrix：authoring API 已经把它静态展开为多个 typed `getitem` slice。

## Row-major 边界

FlyRuler 的 `x/xd/u/p/y/effects` flat vector 总是 NumPy row-major。CasADi `vec()` 是 column-major，所以矩阵 pack/unpack 必须显式转置：

```python
flat = ca.vec(matrix.T)
matrix = ca.reshape(flat, cols, rows).T
```

此转换发生在生成模块的 pack/unpack、reshape 与 flatten 边界。Block 内部使用自然 CasADi matrix，native/C++ wrapper 只转发 flat buffer，不能再次改变元素顺序。

这些转换的源码同样只由 lowerer 生成。generator 知道 public output 的 path、shape 和 flat slice，却不需要知道 NumPy 的 `asarray(...).reshape(-1)` 与 CasADi 的 `vec(matrix.T)` 如何拼写。因此 expression、公共向量和 SO3 storage 共用一套 row-major 规则。

## 结构模板

| 模板 | 职责 |
| --- | --- |
| `module.py.jinja2` | 唯一顶层模块结构，按执行阶段组合其它生成片段 |
| `resource_init.jinja2` | 构造 backend interpolator |
| `payload_loader.jinja2` | 从 system artifact 加载外置数组 |
| `unpack_pack.jinja2` | flat vector 与 path-keyed signal bus 转换 |
| `block_functions.jinja2` | Block Phase 1/Phase 2 |
| `jacobian_functions.jinja2` | JAX forward-mode / CasADi symbolic Jacobian 与 SO3 tangent projection |
| `system_functions.jinja2` | 路由、调度、输出与 constraint assembly |
| `discrete_fn.jinja2` | 固定 Butcher tableau 单步积分 |
| `so3_*.jinja2` | 按 plan 需要生成 Quaternion/RotationMatrix helper |

未使用的 SO3、resource 和 mutable indexing helper 不应进入生成 source。`PythonModuleGenerator._render_source()` 先准备 dimensions/defaults、resource、pack/unpack、Block、SO3、system 与 discrete 段，再一次性渲染 `module.py.jinja2`。模板只消费已经准备好的简单 context，不查询 Rust plan，也不重复推导 shape；lowerer 不渲染模块或读取 plan，generator 不实现 backend 数组 helper；较大的 emitter 保留为运行阶段边界，不再为单个模板调用继续抽取私有 wrapper。

System Jacobian 不作为普通 expression op lowering。Rust `JacobianPlan` 已携带展开后的 dependency expression、公开 output/wrt metadata 和稳定 leaf inputs；generator 为各个实际需要的 execution slice 生成纯 Block kernel。JAX kernel 在函数内部构造 `jax.jacfwd` 的局部 closure，SO3 wrt 以零 tangent 为查询点；CasADi kernel引入独立 SX tangent/storage symbol并调用 `ca.jacobian`。若 output 是 SO3，两者再用相同解析 projection 把 ambient differential映射成 3 行右平凡化结果。NumPy 在渲染任何源码前由 capability validation 拒绝该 query。

## CasADi 二次编译

```text
fly_ruler_core/codegen/casadi/
├── spec.py       # target-specific public specs
├── api.py        # backend boundary validation + target dispatch
├── functions.py  # continuous/constrain/discrete Function
├── native.py     # native source/cache/recovery/runtime wrapping
├── builder.py    # CMake process boundary
├── project.py    # C++/PX4 source/cache/export
└── templates/
```

`spec.py` 使用三个不继承的配置类型：`NativeCodegenSpec` 只包含 batch/thread/build/cache，C++ 与 PX4 spec 只包含输出目录和工程命名；三者都提供相同的 `verbosity` 和默认启用的 `color`，但不为此建立配置继承树。所有 target 共享已经序列化到 CasADi backend artifact 的三个 Function：

`api.py` 不执行编译、文件写入或 artifact 恢复，只检查输入 backend 并按照具体 spec 类型 dispatch。native 的冷构建、warm 恢复、manifest 依赖和 runtime 包装集中在 `native.py`；C++/PX4 的 content-addressed cache、模板渲染及向用户可编辑目录复制集中在 `project.py`。这种布局刻意让一个 target 的完整生命周期可以从上到下阅读，而不是拆成只调用一次的 cache/generator/export helper 或 target class 层级。

```text
continuous_fn(t,x,xd,u,p) → xdot, xd_next, y, effects
constrain_fn(t,x,xd,u,p)  → x_constrained
discrete_fn(t,x,xd,u,p)   → x_next, xd_next, y_next, effects_next
```

CasADi C API 的 `sz_arg/sz_res/iw/w` workspace 大小在生成期固定。`sz_arg/sz_res` 不等于公开函数参数数量：带 interpolant、Jacobian 或其它内部 Function call 的生成代码会使用额外 pointer slots 传递子函数参数和结果。native wrapper 必须按每个 `*_work()` 返回的完整尺寸，为每个 worker 持有独立的 `arg/res/iw/w` 与 CasADi memory slot；每步只复用并填写这些预分配数组，不在热路径创建 vector。C++/PX4 wrapper 同样不得把公开 input/output arity 当作 CasADi pointer workspace 大小。

Function 边界会对 `xdot/xd/y/effects/constrain` 输出显式调用 `ca.densify()`。FlyRuler 的 ABI 始终是 layout 声明的完整 dense flat vector；CasADi structural sparsity 可以保留在 Function 内部，但不能直接暴露给 C result pointer，否则 `eye/zeros` 等稀疏子表达式只写 nonzero storage并使后续 slice 错位。native Python、C++ 和 PX4 因而共享完全相同的 dense buffer 语义。

effects 是正式 ABI 空间而不是无布局的附带返回值。Python generated module 定义 `_N_E`，`CompiledModel.n_e` 与 `model.effects.total_size` 读取同一 compiled effect plan；native extension 和生成的 C++/PX4 wrapper 定义 `N_E`，`model_info.json` 记录 `n_e`。所有 target 必须使用该常量分配第四个 result buffer，不能从当前输出内容或 effect 个数猜测标量长度。

## Native 与 project API

```python
from fly_ruler_core.codegen import (
    CppProjectCodegenSpec,
    NativeCodegenSpec,
    Px4ModuleCodegenSpec,
    codegen,
)

native = codegen(
    casadi_model,
    NativeCodegenSpec(batch_size=8, num_threads=4, verbosity="debug", color=True),
)
cpp = codegen(
    casadi_model,
    CppProjectCodegenSpec(output_dir="generated/cpp", verbosity="detailed"),
)
px4 = codegen(
    casadi_model,
    Px4ModuleCodegenSpec(output_dir="generated/px4", verbosity="summary"),
)
```

native 返回普通 NumPy `CompiledModel`，不会引入动态转发 wrapper。C++/PX4 返回 `CodegenProject`，其 `artifact` 描述缓存产物，`output_dir` 是面向用户二次开发的复制目录。

## Codegen 进度与 CMake 输出

codegen 使用与 Compiler 相同的 `CompilationEvent/CompilationReport`。native report 位于 `native.compilation_report`，工程导出 report 位于 `project.compilation_report`；第二阶段 report 不覆盖输入 CasADi model 上的第一阶段 report。

`summary` 显示 native/project cache 与总耗时；`detailed` 增加 CasADi Function、C source、wrapper/templates、artifact、CMake configure/build、module load 和用户目录 export；`debug` 还显示 native/project key、lock、CMake 完整命令，并把 CMake stdout/stderr 实时镜像到终端。`color=True` 默认使用与 Compiler 相同的 Rich renderer，`color=False` 强制纯文本。所有级别仍把完整外部输出写入 native artifact 的 `configure.log` 和 `build.log`。

CMake 命令失败时，终端显示失败阶段、日志路径和最后 20 行，随后抛出异常；native 实现会把完整 source/build/log 目录保留到同一 system artifact 的 `failed/<native-key>`。这不是静默 fallback：失败 target 不会发布 manifest，也不会参与后续 cache hit。

## 缓存命中顺序

native key 包含 CasADi backend key、batch/thread/build 配置、Python ABI、平台、CasADi/pybind11/toolchain version 和 codegen/template fingerprint。`native.py` 必须在加载 CasADi Function、生成 C 和执行 CMake 之前检查 manifest；否则 warm cache 对 GTM 这类大型符号模型没有意义。project target 同样先检查 content-addressed manifest，命中后只更新用户指定的导出目录。

详细产物树、manifest 与 policy 见[编译产物与缓存](/dev/core/artifacts)。

## 测试要求

- operation metadata 由 Rust 单测验证。
- 每个 supported operation 必须构建真实 System，在 NumPy、CasADi、JAX 下执行并比较 layout 与数值；JAX 同时执行 `jax.jit`。
- differentiable operation 对比 CasADi/JAX Jacobian。
- unsupported operation 检查稳定的 capability error 和完整 path。
- CasADi-supported operation 通过 native 合并模型回归。
- source substring 测试只保留少量语法 smoke，不能替代端到端数值测试。
