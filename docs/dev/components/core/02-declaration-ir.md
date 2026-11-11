# 声明与 IR

声明期只做一件事：把 Python 函数体里的每一次调用翻译成 Rust 侧的 IR 条目。这一层构造后端无关的表达式与模型结构，不执行仿真；配置常量和参数默认值可包含数值，符号表达式还会在后续 lowering 中转为后端表示。

## 声明层的三个文件

| 文件 | 内容 |
| --- | --- |
| `python/fly_ruler_core/api/declarations.py` | 用户可见的声明函数：`input`、`state`、`dstate`、`param`、`output`、`effects`、`jacobian`、`dynamics`、`next_step`、`constrain`、`export`、`connect` |
| `python/fly_ruler_core/api/definitions.py` | `@fr.block` 与 `@fr.system`：`BlockDefinition`、`ConfiguredBlockDefinition`、`SystemDefinition`、`ConfiguredSystemDefinition` |
| `python/fly_ruler_core/api/shape.py` | 形状与 dtype 推断：`normalize_dim`、`infer_dim`、`infer_sequence_dim`、`infer_dtype`、`as_signal` |

`api/math_namespace.py` 与 `api/resource_namespace.py` 是两个门面：前者把数学函数接到 Rust 暴露的表达式构造器上，后者实现 `fr.resource.*`（插值表等资源）。

## 组件说明元数据

`BlockDefinition` 与 `SystemDefinition` 在包装声明函数时保留原始 `__doc__`，并用 `inspect.cleandoc(fn.__doc__ or "")` 生成完整的 `description`。实例化 Block、构建根 System 和实例化嵌套 System 时，分别通过 `begin_block(..., description=...)`、`begin_system(..., description=...)` 和 `begin_subsystem(..., description=...)` 把说明写入 Rust IR。带配置的定义继承同一机制，无需重复声明描述参数。

`BlockIr` 和 `SystemIr` 的 `description` 使用 serde 默认值：旧 IR 未提供时为空串，合成计算块也使用空说明。`ffi/utils.rs` 的 `system_ir_to_artifact_schema` 显式导出块和每层系统的描述，因而 `model.program.system_ir`、缓存、保存/加载和 `system_ir.json` 都保留说明。Python 与 Rust 保存原始 Markdown/TeX 字符串，不做 HTML 预转义；[Graph](../graph.md) 统一完成格式解析、数学渲染与折叠。

描述属于系统 artifact 的规范内容，修改说明会改变系统及下游内容键；数值执行方程与向量布局不受影响。

## 装饰器做什么

`@fr.block` 的语义是「按签名实例化」：

- `definitions.py` 用 `inspect.Signature` 读取函数签名（`_signature`），据此把位置参数、关键字参数与配置对象映射成调用参数；
- 带 `config=` 时走 `ConfiguredBlockDefinition`，用 `_validate_config` 检查配置类型（Pydantic 模型），配置字段在声明期就固定成常量；
- 每次调用都会在 `PyIrBuilder` 上开一个新的块作用域；块函数体里调用的 `fr.state`、`fr.input`、`fr.output`、`fr.dynamics` 全部写进这个块。

`@fr.system` 与之平行：`SystemDefinition.build(...)` 返回可交给编译器的 `PyIrBuilder`，`SystemDefinition.__call__` 在父作用域中组装子系统。可按配置常量选择结构；依赖运行期 Signal 的分支应使用表达式操作，不能以 Python 布尔分支求值。系统作用域里的 `fr.connect` 连接子系统端口，`fr.export` 决定根系统的输出。

## 声明函数写进 IR 的内容

| 声明 | IR 中的含义 |
| --- | --- |
| `fr.input` / `fr.output` | 端口规格（`PyPortSpec`：名称、维度、dtype、流形、单位、描述） |
| `fr.state` / `fr.dstate` | 状态与状态导数；`fr.dynamics({x: rhs})` 与 `fr.next_step({x: f(x)})` 分别登记连续与离散方程 |
| `fr.param` | 运行期可覆盖的参数，带默认值与元数据 |
| `fr.effects` | 派生量（不算进状态导数，但会随步进一起计算） |
| `fr.jacobian(output=..., wrt=..., name=...)` | 延迟到编译期计算的雅可比计划（`PyJacobianPlan`） |
| `fr.constrain` | 每步之后的投影/裁剪 |

错误分属声明与编译边界：配置、作用域、名称及部分形状错误会在调用时抛出；缺少方程、未连接端口等模型结构问题由 Rust 编译检查汇总。前置检查失败时不会继续所有后续 pass，不能假定一次调用能收集全部问题。

## Rust 侧：构建器与语义 IR

正常声明路径直接操作 Rust 的 `PyIrBuilder`，由绑定维护 Rust 侧模型与表达式。JSON 导出用于检查与产物存储，不表示 Python 先维护一份独立 `SystemSchema` 再交给 Rust 的建模流程。

| 模块 | 内容 |
| --- | --- |
| `rust/src/model/` | 实体与拓扑：`entity.rs`（块、端口、系统）、`topology.rs`、`path.rs`（路径格式）、`types.rs`（dtype、维度、流形、输出来源）、`ids.rs` |
| `rust/src/ir/call.rs` | 用户算子定义、静态属性 schema 与调用需求收集 |
| `rust/src/ir/expr.rs`、`dag.rs` | 共享表达式节点、索引项与紧凑拓扑引用文档 |
| `rust/src/ir/interface.rs` | 块接口元数据（端口、维度、dtype） |
| `rust/src/ir/port.rs`、`system.rs` | 端口与系统结构 |
| `rust/src/ir/kind.rs` | IR 层语义枚举（`SignalKind`、`ResourceKind` 等） |
| `rust/src/ir/analysis.rs` | IR 的静态分析 |
| `rust/src/ffi/authoring.rs`、`builder.rs` | `PySignal`、`PyResource`、`PyBlockHandle`、`PySubsystemHandle` 与 `PyIrBuilder` |

Python 不再持有第二份模型：`PyIrBuilder` 是 Rust 对象的句柄，声明结束后交给 `PyCompiler`。

## 表达式复用保留共享

信号内部的表达式体由不可变 `Arc<ExprNode>` 共享。重复使用中间 Signal 不深拷贝子图；分析、路径替换和元数据推断在各自查询范围内消重。表达式导出使用局部拓扑节点表，加载恢复共享体；后端继续访问同一只读节点接口。实际根节点数、累计创建量与 IR 保留量分别记录，详见[预算与阶段诊断](15-compilation-resources.md)。

## 资源与载荷

`fr.resource.*` 的值不进 IR，只留引用。`model/payloads.py` 的 `PAYLOADS`（`PayloadRegistry`）在 `externalize` 时把大于阈值（`DEFAULT_EXTERNALIZE_THRESHOLD = 1024`）的数组替换成 `PayloadRef`，真正的数组由 `collect` 收集、`save`/`load` 持久化，lowering 时用 `resolve` 还原。这样跨 FFI 传递的只有元数据。

## 改这一层要注意什么

- **新增声明函数**：同时改 `api/declarations.py`、Rust 的 `ffi/builder.rs` 与 `ir/`，并同步 `python/fly_ruler_core/_core.pyi`；漏掉 `.pyi` 会被 `just check` 抓住。
- **不要在后端分支**：声明函数里出现 `if backend == ...` 说明设计错了，差异应该落在 lowering。
- **诊断优先**：能在编译期发现的错误就不要留到运行期；新增检查写进 `rust/src/compiler/check.rs` 并补 Rust 测试。
- **形状推断保持唯一入口**：Rust `ir/metadata.rs` 是表达式维度与 dtype 校验的事实源，块实现不要自己写一套；用户算子的端口规格也在此校验。

## 验证

| 命令              | 覆盖                                  |
| ----------------- | ------------------------------------- |
| `just _test-rust` | IR、拓扑与检查器的 Rust 测试          |
| `just test`       | 声明函数与装饰器的 Python 测试        |
| `just check`      | ruff 与 mypy（含 `_core.pyi` 一致性） |

## 深入源码

[声明上下文与实例构建](07-declaration-build.md) 按装饰器、构建作用域、句柄与连接逐步展开。

## 相关页面

- [架构与分层](01-architecture.md)：三层职责与不变量
- [编译与计划](03-compile-plan.md)：IR 之后发生什么
- [API 参考：core](/api/core/index)：公开签名
