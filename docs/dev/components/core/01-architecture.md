# 架构与分层

[系统架构与阶段契约](19-system-architecture.md)定义三个交接对象、数据所有权与模块依赖的目标架构。本章的具体实现入口与早期设计分工分别按其上下文阅读；目标职责以该架构章为准。

`fly_ruler_core` 由三部分组成：Python 声明层、Rust 内核（模型、IR、编译与规划）、以及 Python 侧的后端 lowering 与运行时。三者职责清晰，改动时先判断属于哪一层，否则很容易只在一个后端上通过。

## 分层

```mermaid
flowchart TB
  decl["Python 声明层<br/>api/_declarations.py、api/_definitions.py"]
  ffi["PyO3 边界<br/>rust/src/ffi/"]
  model["Rust 模型<br/>rust/src/model/"]
  ir["Rust IR<br/>rust/src/ir/"]
  compiler["Rust 编译与规划<br/>rust/src/compiler/"]
  analysis["活根与资源分析<br/>算子能力与绑定<br/>_PlanExpressions / SSA"]
  lower["Python lowering 与代码生成<br/>codegen/、integrator/"]
  store["产物存储<br/>artifacts/"]
  runtime["运行时与视图<br/>runtime/"]
  decl --> ffi --> model --> ir --> compiler --> analysis --> lower
  compiler --> store
  lower --> store
  store --> runtime
```

| 层 | 目录 | 职责 | 不该出现的东西 |
| --- | --- | --- | --- |
| 声明层 | `python/fly_ruler_core/api/` | `@fr.block`、`@fr.system`、`state`/`input`/`param`/`dynamics`/`connect` 等声明函数，把声明写进 `PyIrBuilder` | 数值计算、后端分支、第二套建模图 |
| 绑定层 | `rust/src/ffi/` | 把 Rust 的 IR、编译器与运行时元数据包装成 `Py*` 类型，只做边界转换 | 算法、状态机、并行逻辑 |
| 模型与 IR | `rust/src/model/`、`rust/src/ir/` | 实体与拓扑（`entity`、`topology`、`path`、`types`）、语义 IR（`expr`、`interface`、`port`、`system`、`kind`、`analysis`） | Python 概念、UI 与渲染 |
| 编译与规划 | `rust/src/compiler/` | 静态检查、布局、调度、切片、雅可比、表达式 lowering、计划与诊断 | 后端数组操作 |
| 编译分析 | `python/fly_ruler_core/codegen/expressions.py`、`codegen/python/analysis.py`、`codegen/resources.py`、`operators/_requirements.py` | 活根与阶段视图、能力、类型化资源与算子绑定快照、阶段 SSA | 运行期值缓存、重新解释 Rust 调度 |
| lowering | `python/fly_ruler_core/codegen/`、`integrator/` | 生成后端源码与符号图、使用积分表，不创建数值运行实例 | 数值绑定、变量视图、重新检查结构 |
| 数值运行时 | `python/fly_ruler_core/runtime/` | 绑定目标文件，创建变量视图、独立工作区与批量执行实例 | 源码生成、发布产物、重新检查结构 |
| 产物存储 | `python/fly_ruler_core/artifacts/` | 内容寻址存储、manifest、布局与归档 | 后端数值执行、导入未知提供者 |

Python 与 Rust 的分工有一条硬边界：**声明层只写 `PyIrBuilder`，Rust 不读 Python 对象**。信号、端口与资源的载荷由 Python 侧处理（`api/_assets.py` 的声明收集与 `model/assets.py` 的只读资产），Rust 只接收编译元数据。

## 不变量

- **路径是公共定位方式**：`Root.plant::x` 是根系统下 `plant` 的信号 `x`；Rust 的 `PortId`、`BlockId` 不出现在用户可见 API 里（`python/fly_ruler_core/_core.pyi` 里的 `Py*` 类型是内部契约，用户看到的是 `Signal` 等别名）。
- **结构错误只有一次机会**：静态检查集中在 `rust/src/compiler/check.rs`，诊断汇总成 `PyDiagnostic` 清单，在编译期一次性抛出；运行期不再重复检查结构。
- **语义一致优先于实现复用**：NumPy、CasADi、JAX 三条 lowering 路径各自实现（`codegen/python/numpy_lowering.py`、`casadi_lowering.py`、`codegen/casadi/`），一致性由 `tests/core/codegen` 与同一份计划保证。
- **计划是唯一事实源**：`PyCompiledPlan` 决定变量空间、布局与切片，`ModelProgram` 另行拥有数值设置与数学准备资源；运行时视图（`runtime/variable.py`）与后端 lowering 都从计划读，不从声明读。
- **后端实现可替换**：`BackendGenerator` 和 `RuntimeOps` 是公开协议；`codegen/protocols.py` 拥有 `BackendGenerator`，`runtime/protocols.py` 拥有 `RuntimeOps` 与执行提供者 `BackendRuntime`；`backends.py` 的 `Backend` 只组合两类工厂。内置后端对象位于 `backends.py`。

## 从声明到执行的六个阶段

1. **声明期**（Python）：块与系统的函数体执行一次，`api/_declarations.py` 把信号、方程与连接交给 `PyIrBuilder`。封口后交付 `ModelDeclaration`，其 Rust IR 与源资产独立于声明作用域。构造后端无关的共享 DAG，配置常量和默认值可以是数值，不执行仿真；`BuildOptions` 按实际节点与深度限制声明规模，不接管进程内存。
2. **IR 构建**（Rust）：`ffi/builder.rs` 把调用累加成 `SystemIr`，`ir/analysis.rs` 做静态分析，`ffi/diagnostic.rs` 收集诊断。
3. **静态检查与规划**（Rust）：`compiler/check.rs` 校验结构，`compiler/materialize.rs` 物化，`compiler/plan.rs` 产出 `CompiledPlan`（变量空间、布局、`layout.rs`、`schedule.rs`、`execution_slice.rs`、`jacobian.rs`、`lower.rs`）。
4. **lowering 与代码生成**（Python）：`_PlanExpressions` 从计划切片建立共同阶段根，能力、资源和 SSA 消费同一事实；`compiler/_generation.py` 按 target 调用 `codegen/` 生成 `ArtifactDraft`。CasADi 以 MX 系统图装配自动选择的 SX/MX Block，标准图用于持久化与 AD，融合图只供 C 目标生成。
5. **产物落盘**：准备阶段发布闭合 plan；生成阶段按模型事实、目标与活算子要求确定身份。`compiler/_identity.py` 组装身份，`compiler/_generation.py` 和 `projects.py` 分别决定目标及工程的缓存与生成顺序；`artifacts/store.py`、`_publication.py` 提供锁、staging、manifest、inventory 与原子提交，`codec.py` 解码模型/目标，不建立运行实例。工程内容身份与用户导出目录分离。
6. **运行**：`runtime/instance.py` 的 `RuntimeInstance` 把对 `TargetProgram` 的引用、`BoundProgram` 与独立执行 provider 组合起来，对外暴露变量视图与执行函数；函数集不携带 Python 编译分析。

## 相关页面

- [声明与 IR](02-declaration-ir.md)：声明期到语义 IR
- [编译与计划](03-compile-plan.md)：静态检查、布局与调度
- [后端与代码生成](04-backends-codegen.md)：协议、内置后端与 lowering
- [运行时与产物](05-runtime-artifacts.md)：变量视图、批量模型与存储
- [扩展 core](06-extending.md)：新增算子、后端与验证路径
