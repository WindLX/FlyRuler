# 声明与 IR

声明期只做一件事：把 Python 函数体里的每一次调用翻译成 Rust 侧的 IR 条目。这一层构造后端无关的表达式与模型结构，不执行仿真；配置常量和参数默认值可包含数值，符号表达式还会在后续 lowering 中转为后端表示。

## 声明层的三个文件

| 文件 | 内容 |
| --- | --- |
| `python/fly_ruler_core/api/_declarations.py` | 用户可见的声明函数：`input`、`state`、`dstate`、`param`、`output`、`effects`、`jacobian`、`dynamics`、`next_step`、`constrain`、`export`、`connect` |
| `python/fly_ruler_core/api/_definitions.py` | `@fr.block` 与 `@fr.system`：`BlockDefinition`、`ConfiguredBlockDefinition`、`SystemDefinition`、`ConfiguredSystemDefinition` |
| `python/fly_ruler_core/api/_values.py` | 形状与 dtype 推断：`_normalize_dim`、`_numeric_array`、`_as_signal` |

`api`、`api.types` 是支持的公开入口；`BuildOptions`、`build_options`、`BuildBudgetError` 从 `api` 导出；其余实现文件以下划线命名，不独立导出。`api.types` 中的 `NumericValue`、`ExpressionValue`、`ArrayValue` 分别说明常量、表达式与显式数组构造输入。

`api/_math.py` 与 `api/_resources.py` 是两个门面：前者把数学函数接到 Rust 暴露的表达式构造器上，后者实现 `fr.resource.*`（插值表等资源）。

## 组件说明元数据

`BlockDefinition` 与 `SystemDefinition` 在包装声明函数时保留原始 `__doc__`，并用 `inspect.cleandoc(fn.__doc__ or "")` 生成完整的 `description`。实例化 Block、构建根 System 和实例化嵌套 System 时，分别通过 `begin_block(..., description=...)`、`begin_system(..., description=...)` 和 `begin_subsystem(..., description=...)` 把说明写入 Rust IR。带配置的定义继承同一机制，无需重复声明描述参数。

`BlockIr` 和 `SystemIr` 的 `description` 使用 serde 默认值：旧 IR 未提供时为空串，合成计算块也使用空说明。`ffi/utils.rs` 的 `system_ir_to_artifact_schema` 显式导出块和每层系统的描述，因而 `model.program.system_ir`、缓存、保存/加载和 `system_ir.json` 都保留说明。Python 与 Rust 保存原始 Markdown/TeX 字符串，不做 HTML 预转义；[Graph](../graph.md) 统一完成格式解析、数学渲染与折叠。

描述属于系统 artifact 的规范内容，修改说明会改变系统及下游内容键；数值执行方程与向量布局不受影响。

## 装饰器做什么

`@fr.block` 的语义是「按签名实例化」：

- `_definitions.py` 用 `inspect.Signature` 读取函数签名（`_signature`），构造用于检查与补全的实例调用签名；执行时位置参数、关键字参数与配置对象原样传给回调；
- 带 `config=` 时走 `ConfiguredBlockDefinition`，用 `_validate_config` 检查配置类型（Pydantic 模型），配置字段在声明期就固定成常量；
- 每次调用都会在 `PyIrBuilder` 上开一个新的块作用域；块函数体里调用的 `fr.state`、`fr.input`、`fr.output`、`fr.dynamics` 全部写进这个块。

`@fr.system` 与之平行：`SystemDefinition.build(...)` 返回可交给准备流程的 `ModelDeclaration`，`SystemDefinition.__call__` 在父作用域中组装子系统。可按配置常量选择结构；依赖运行期 Signal 的分支应使用表达式操作，不能以 Python 布尔分支求值。系统作用域里的 `fr.connect` 连接子系统端口，`fr.export` 决定根系统的输出。

## 声明函数写进 IR 的内容

| 声明 | IR 中的含义 |
| --- | --- |
| `fr.input` / `fr.output` | 端口规格（`PyPortSpec`：名称、维度、dtype、流形、单位、描述） |
| `fr.state` / `fr.dstate` | 状态与状态导数；`fr.dynamics({x: rhs})` 与 `fr.next_step({x: f(x)})` 分别登记连续与离散方程 |
| `fr.param` | 运行期可覆盖的参数，带默认值与元数据 |
| `fr.effect` | 带 unit/description 的诊断量，dim/dtype 由表达式推断或显式校验；不创建连接端口 |
| `fr.jacobian(output=..., wrt=..., name=...)` | 延迟到编译期计算的雅可比计划（`PyJacobianPlan`） |
| `fr.constrain` | 每步之后的投影/裁剪 |

`BlockIr.effects` 保存诊断表达式，effect_metadata 按同一局部名保存逻辑 dtype、unit 和 description。这组数据不加入输入/输出端口表；System 的合成执行块用 effect_output_paths 保留声明系统的公开身份。compiler 的 EffectLayout 将这些事实关联到原有排序槽位，FFI 与 ModelDescription 共用该布局，保存恢复和记录器不再自行推测诊断类型。

错误分属声明与编译边界：配置、作用域、名称及部分形状错误会在调用时抛出；缺少方程、未连接端口等模型结构问题由 Rust 编译检查汇总。前置检查失败时不会继续所有后续 pass，不能假定一次调用能收集全部问题。

## 输入转换与声明契约

`_values.py` 统一解释声明值，而不是根据未知对象的 `shape` 或 `dtype` 属性猜测类型。数值输入通过 NumPy 的数组转换契约进入，检查为零至二维实数或布尔数据，再从同一个数组取得形状和类型；字符串、复数、对象数组与不规则序列报告 `TypeError`。数值标量仍使用 `(1,)` 存储约定，矩阵单例轴不被删除。

显式维度只接受非负 Python 整数或其 list/tuple，拒绝 bool、浮点与字符串；不调用 `int()` 修正用户输入。默认值只能是数值常量，Signal 仅用于表达式。含 Signal 的序列通过 `fr.math.vector`、`fr.math.matrix` 显式构造，由 Rust 保留符号依赖。

数组转换不建立第二份 IR；`api/_assets.py` 在声明作用域收集快照，封口后由 `ModelDeclaration.assets` 独立拥有，默认值输入校验位于 `api/_values.py`。资源声明保存源数据与规则；插值系数在 compiler.prepare 中求解，矩阵紧凑结构与后端布局各自保持既有数学。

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

Python 不维护第二份模型图：`PyIrBuilder.finalize()` 返回只读 `PySystemIr`；`System.build()` 把它与独立源资产组合为 `ModelDeclaration`，准备流程通过 `PyCompiler.compile_from_ir()` 消费封口 IR。

## 表达式复用保留共享

信号内部的表达式体由不可变 `Arc<ExprNode>` 共享。重复使用中间 Signal 不深拷贝子图；分析、路径替换和元数据推断在各自查询范围内消重。表达式导出使用局部拓扑节点表，加载恢复共享体；后端继续访问同一只读节点接口。实际根节点数、累计创建量与 IR 保留量分别记录，详见[预算与阶段诊断](15-compilation-resources.md)。

## 资源与载荷

`fr.resource.*` 的大数组不进 IR，只留引用。`api/_assets.py` 的声明收集器保存数值快照，默认超过 1024 个元素的物理数组外置，声明封口时只移交实际引用的资产。`model/assets.py` 提供不可写的 `SourceAssets` 和无状态引用解析；外置引用必须显式传入所属资产。`artifacts/_assets.py` 负责 NPZ 读写，准备与生成不读取全局声明注册表。作用域外创建的常量随表达式内联，允许稍后的多个声明独立复用。

## 改这一层要注意什么

- **新增声明函数**：同时改 `api/_declarations.py`、Rust 的 `ffi/builder.rs` 与 `ir/`，并同步 `python/fly_ruler_core/_core.pyi`；漏掉 `.pyi` 会被 `just check` 抓住。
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
