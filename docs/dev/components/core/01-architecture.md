# 架构与分层

`fly_ruler_core` 由三部分组成：Python 声明层、Rust 内核（模型、IR、编译与规划）、以及 Python 侧的后端 lowering 与运行时。三者职责清晰，改动时先判断属于哪一层，否则很容易只在一个后端上通过。

## 分层

```mermaid
flowchart TB
  decl["Python 声明层<br/>api/declarations.py、api/definitions.py"]
  ffi["PyO3 边界<br/>rust/src/ffi/"]
  model["Rust 模型<br/>rust/src/model/"]
  ir["Rust IR<br/>rust/src/ir/"]
  compiler["Rust 编译与规划<br/>rust/src/compiler/"]
  lower["Python lowering 与代码生成<br/>codegen/"]
  store["产物存储<br/>artifacts/"]
  runtime["运行时与视图<br/>runtime/、integrator/"]
  decl --> ffi --> model --> ir --> compiler --> lower
  compiler --> store
  lower --> runtime
  store --> runtime
```

| 层 | 目录 | 职责 | 不该出现的东西 |
| --- | --- | --- | --- |
| 声明层 | `python/fly_ruler_core/api/` | `@fr.block`、`@fr.system`、`state`/`input`/`param`/`dynamics`/`connect` 等声明函数，把声明写进 `PyIrBuilder` | 数值计算、后端分支、第二套建模图 |
| 绑定层 | `rust/src/ffi/` | 把 Rust 的 IR、编译器与运行时元数据包装成 `Py*` 类型，只做边界转换 | 算法、状态机、并行逻辑 |
| 模型与 IR | `rust/src/model/`、`rust/src/ir/` | 实体与拓扑（`entity`、`topology`、`path`、`types`）、语义 IR（`expr`、`interface`、`port`、`system`、`kind`、`analysis`） | Python 概念、UI 与渲染 |
| 编译与规划 | `rust/src/compiler/` | 静态检查、布局、调度、切片、雅可比、表达式 lowering、计划与诊断 | 后端数组操作 |
| lowering 与运行时 | `python/fly_ruler_core/codegen/`、`runtime/`、`integrator/` | 生成后端源码与可调用对象、变量视图、批量模型、RK 表 | 结构检查（已在前一阶段完成） |
| 产物存储 | `python/fly_ruler_core/artifacts/` | 内容寻址存储、manifest、布局与归档 | 数值设置的解释 |

Python 与 Rust 的分工有一条硬边界：**声明层只写 `PyIrBuilder`，Rust 不读 Python 对象**。信号、端口与资源的载荷由 Python 侧处理（`payloads.py` 的 `PAYLOADS`），Rust 只接收编译元数据。

## 不变量

- **路径是公共定位方式**：`Root.plant::x` 是根系统下 `plant` 的信号 `x`；Rust 的 `PortId`、`BlockId` 不出现在用户可见 API 里（`python/fly_ruler_core/_core.pyi` 里的 `Py*` 类型是内部契约，用户看到的是 `fr.Signal` 等别名）。
- **结构错误只有一次机会**：静态检查集中在 `rust/src/compiler/check.rs`，诊断汇总成 `PyDiagnostic` 清单，在编译期一次性抛出；运行期不再重复检查结构。
- **语义一致优先于实现复用**：NumPy、CasADi、JAX、Torch 四条 lowering 路径各自实现（`codegen/python/numpy_lowering.py`、`casadi_lowering.py`、`codegen/casadi/`），一致性由 `tests/core/codegen` 与同一份计划保证。
- **计划是唯一事实源**：`PyCompiledPlan` 决定变量空间、布局与切片；运行时视图（`runtime/variable.py`）与后端 lowering 都从计划读，不从声明读。
- **后端实现可替换**：`fr.Backend`、`BackendGenerator`、`RuntimeOps` 都是公开协议（`backend_spec.py`），内置后端只是注册在 `backends.py` 里的实现。

## 一次编译的六个阶段

1. **声明期**（Python）：块与系统的函数体执行一次，`api/declarations.py` 把信号、方程与连接交给 `PyIrBuilder`。构造后端无关的结构与表达式，配置常量和默认值可以是数值，不执行仿真。
2. **IR 构建**（Rust）：`ffi/builder.rs` 把调用累加成 `SystemIr`，`ir/analysis.rs` 做静态分析，`ffi/diagnostic.rs` 收集诊断。
3. **静态检查与规划**（Rust）：`compiler/check.rs` 校验结构，`compiler/materialize.rs` 物化，`compiler/plan.rs` 产出 `CompiledPlan`（变量空间、布局、`layout.rs`、`schedule.rs`、`execution_slice.rs`、`jacobian.rs`、`lower.rs`）。
4. **lowering 与代码生成**（Python）：`compiler/compiler.py` 按 target 调用 `codegen/`，生成后端程序与可调用对象；`codegen/capabilities.py` 在 lowering 前拒绝后端不支持的算子。
5. **产物落盘**：`artifacts/store.py` 的内容寻址存储写系统 IR、计划、后端源码与 native 产物，维护 manifest、文件角色与校验和。
6. **运行**：`runtime/model.py` 的 `CompiledModel` 把 `GeneratedModule`、计划与后端对象组合起来，对外暴露变量视图与执行函数。

## 相关页面

- [声明与 IR](02-declaration-ir.md)：声明期到语义 IR
- [编译与计划](03-compile-plan.md)：静态检查、布局与调度
- [后端与代码生成](04-backends-codegen.md)：协议、内置后端与 lowering
- [运行时与产物](05-runtime-artifacts.md)：变量视图、批量模型与存储
- [扩展 core](06-extending.md)：新增算子、后端与验证路径
