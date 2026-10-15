# 检查、布局与执行计划

编译器把声明期 `SystemIr` 逐步变成拓扑、向量映射、调度与依赖切片，最后经 PyO3 暴露为 `PyCompiledPlan`；这些结构共同决定后端生成和 Python runtime 的索引语义。用户侧入口见[声明模型](../../../guide/components/core/01-declare.md)、[编译模型](../../../guide/components/core/03-compile.md)与[变量空间](../../../guide/components/core/04-run.md)。

## 源码阅读表

| 源码（相对 `packages/fly_ruler`） | 阅读重点 |
| --- | --- |
| `rust/src/ffi/compiled.rs` | `compile_system_ir_inner` 阶段顺序及 `PyCompiledPlan` 对外属性 |
| `rust/src/compiler/check.rs` 及子模块 | flatten 后的静态诊断及诊断收集 |
| `rust/src/compiler/materialize.rs`、`lower.rs` | SystemIR 到 Topology、端口路径注册及合成 Expr block |
| `rust/src/compiler/route.rs`、`schedule.rs` | 代理端口解析、未连接错误、块依赖和代数环 |
| `rust/src/compiler/layout.rs`、`plan.rs` | public SignalMapping、manifold 与每块运行上下文 |
| `rust/src/compiler/execution_slice.rs`、`jacobian.rs` | 执行切片的表达式依赖回溯与 Jacobian 请求展开 |
| `rust/src/compiler/artifact.rs` | `CompiledPlan` 聚合的分析、物化及诊断字段 |
| `python/fly_ruler_core/compiler/compiler.py`、`runtime/model.py` | Python 编译器消费诊断并由 plan 构造 `ModelDescription` |
| `python/fly_ruler_core/codegen/capabilities.py`、`codegen/python/generator.py` | 后端登记能力语义与 generator 读取计划的边界 |

## 调用链：IR 到 Python 消费者

```mermaid
flowchart LR
  A[PyIrBuilder 的 SystemIr] --> B[prepare_jacobian_queries]
  B --> C[validate / check]
  C -->|含 error diagnostics| Z[仅 diagnostics 的 PyCompiledPlan]
  C -->|通过| D[materialize: Topology + metadata]
  D --> E[RoutingTable]
  D --> F[VectorLayout]
  E --> G[ExecutionSchedule]
  E --> H[ExecutionPlan / BlockContext]
  F --> H
  G --> H
  H --> I[BlockProgram + ExecutionSlices]
  I --> J[CompiledPlan]
  J --> K[PyCompiledPlan getters]
  K --> L[ModelDescription / backend generator / runtime]
```

`compile_system_ir_inner` 首先在可变 IR 上调用 `prepare_jacobian_queries`，再运行 `validate`。若诊断含 error level，函数以 diagnostics 填充并返回 `CompiledPlan::default()` 的包装；因此错误诊断路径不会有 layout、schedule、execution plan 等成功分析产物。无 error 时才执行 `materialize`，依次构造 routing、layout、schedule、execution plan，再从 IR 提取 block programs、建立 execution slices 和 effect layout。layout 先于 schedule 创建，但二者都由物化拓扑独立计算，execution plan 汇合二者及接口信息。

`check` 会递归展平 subsystem 到临时 `SystemIr` 视图，复用统一检查器核对路径、连接存在性与兼容性、算子及参数维数、表达式引用/资源、输出目标与维数、dynamics/constraint/next_step 维数和目标。`DiagnosticCollector` 汇总这些静态检查结果并排序；声明期即时错误、Jacobian query 展开错误、后续物化/路由/调度等 `Result` 错误不保证变成这一组 diagnostics。错误边界不同，调用者应保留 Rust 错误和 compiler diagnostics 两类处理。

`materialize` 为完整系统创建 `Topology` 和稳定路径索引，注册系统输入、块及 ports，再接线并收集 `signal_to_port`、`port_metadata`、interfaces 和默认值。复杂 system output 表达式会通过 lowering 转为合成 Expr 块；这是图拓扑物化的一部分。`lower.rs` 的表达式块 lowering 与 Python generator 的 CasADi/native/其他后端算子翻译是不同层次，排查时需先确认失败发生在哪一层。

## 关键结构与不变量

- `RoutingTable` 把每个消费者端口解析到最终来源端口，穿透 system input/output 代理链；根系统 input 可作为外部输入无来源，非根 subsystem input、块 input 和 system output 必须有来源，否则路由构造返回对应错误。
- `ExecutionSchedule` 是块级拓扑序。输入依赖的来源 output 才产生调度边；状态相关输出不因此产生块顺序依赖。拓扑排序遇到环时返回 `AlgebraicLoop`，并尽可能附上相关块路径。
- `VectorLayout` 从拓扑端口建立 x/z/p/u/y 与 tangent 等映射。根输入和输出名称在布局中排序；块/变量位置依赖布局构造，不应由 Python 声明顺序自行推定。SO(3) 等流形状态的 storage dimension 与 tangent dimension 不同，状态向量与扰动向量索引不能混用。
- `ExecutionPlan` 的 `BlockContext` 固定 block path、输入路由、状态/离散状态/参数切片、输出端口及其来源分类；backend 应消费 plan 的 mapping/context，而不是再解析 DSL 顺序重建索引。
- `BlockProgram` 保留各块的 `state_outputs`、`input_outputs`、`dynamics`、`next_step`、`constraints`、`effects` 表达式根和 `next_step_sample_at` 阶段映射；表达式引用及 path 是切片回溯的依据。`ExecutionSlices` 提供 full、continuous、dynamics、transition、start_transition、end_transition、constraint、observation 八种根集合。
- execution slice 从所需表达式根反向遍历信号引用，经 route 找到物理来源并递归保留生产者输出；结果按既有调度顺序输出，不改变计算语义。它是可执行代码裁剪的依赖闭包，不代表整个 system topology 被删除。
- Jacobian 请求在 materialize 之前展开为 `JacobianPlan`，并可能将所需表达式/接口信息写回 IR；请求的 outputs、wrt 与其依赖切点影响之后的后端 capability 和导数生成。
- `CompiledPlan` 同时承载分析产物、物化映射、默认值、block interfaces/programs、resources、effect layout 和 diagnostics。Python FFI 对 PortId 做路径化封装；model、generator 和 runtime 都从这个只读结果消费语义。

Jacobian 展开按物理路径识别求导节点：`Expander` 沿连接回溯，遇到 `wrt` 或其直接导出的生产者就停止，并把该节点作为独立输入。块输入和子系统输入都可以作为这个边界；普通输出则递归展开 `output_exprs`。因此查询是对计算图中指定节点的偏导，不会寻找数值相同的另一条支路，也不会对派生观测量自动构造逆映射。输出闭包未经过指定节点时，编译器报 `jacobian_no_dependency`。

声明层的 `fr.connect` 与 `fr.export` 会分别为临时表达式建立合成块；重复使用同一个 Python Signal 表达式不保证共享合成输出。直接导出物理端口则保留到生产者的连接。GTM 将真正供给 `Aero.surfaces` 的端口直接导出为 `surface_position`，而 `[舵面, 有效油门]` 的 `actuator_position` 是另一条观测支路。这个差别在 Jacobian 准备阶段已经存在，不能归因于后端常量折叠或执行裁切。

## 贯穿例子：根输入驱动的一阶 plant

沿用[声明构建章节](07-declaration-build.md)中的 `Root.plant`：根输入 `command` 连到 `Root.plant::u`，plant 以 `x` 为连续状态、`gain` 为参数，动力学为 `-gain*x + u`，输出 `position` 来源于 state。物化会把根输入和 plant ports 登记到拓扑，并把 `Root::command` 与 `Root.plant::u` 的连接记录进路由；布局按其各自空间建立 `u`、`x`、`p` 和 `y` 的映射。因为 `position` 是状态相关输出，plant 输入不因该输出而形成输入依赖调度边；而 dynamics 根包含 `u` 和 `x`，因此 dynamics execution slice 会保留输入 route、plant dynamics 以及其依赖。最终 system output `position` 的根路径映射到 plant 的输出端口，`ModelDescription` 再把路径和向量区间提供给 `model.x`、`model.p` 等 Python 变量视图。

把 `position` 改为直接由当前输入计算的 input-dependent output，会影响调度边和对应 execution slice；添加 subsystem 层级会改变路径及代理路由，但根布局入口仍由 root system inputs/outputs 定义；把 Jacobian 请求从 `position wrt x` 改成 `position wrt gain`，则改变编译期 JacobianPlan 及后端是否能登记所需能力。此例说明连接、输出来源分类、向量空间和微分请求分别作用于不同 plan 子结构。

## 修改影响与窄回归

调整静态规则时更新 `check` 子模块及对应错误路径；调整端口实例化或表达式合成时同步物化映射与序列化；改变 source resolution 或输入连接条件时覆盖 subsystem 代理和未连接错误；改变 layout 顺序、流形维度或 tangent 映射时同时检查 Python `VariableInfo`、runtime packing 和 backend unpack/pack；改变 schedule dependency 时覆盖 input-dependent/state-dependent 输出与 algebraic loop；改变 slice root/dependency traversal 时检查 Python/CasADi/native generator 实际请求的各阶段内核；改变 Jacobian 请求结构时检查 capability 登记与各目标导数路径。

| 变更 | 最窄回归命令（在 `packages/fly_ruler/`） |
| --- | --- |
| Python 变量空间和 layout 消费 | `just test-python-one tests/core/test_variable_space.py` |
| 执行切片与 generator 读取 | `just test-python-one tests/core/test_execution_slices.py` |
| Jacobian query 与导数接口 | `just test-python-one tests/core/test_system_jacobian.py` |
| Rust compiler 各阶段内部规则 | `just _test-rust` |

## 相关页面

- [声明上下文与实例构建](07-declaration-build.md)：SystemIR 的 Python 入口及路径形成
- [后端能力与 lowering](09-backend-lowering.md)：plan 如何进入后端目标生成
- [运行时 ABI](10-runtime-abi.md)：layout 与运行时数组及变量视图的对应关系
- [扩展 core](../core/06-extending.md)：跨编译阶段修改影响
- [编译模型用户手册](../../../guide/components/core/03-compile.md)：用户侧编译调用
- [运行模型用户手册](../../../guide/components/core/04-run.md)：变量路径、向量视图和运行时消费
