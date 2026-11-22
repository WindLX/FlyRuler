# 声明上下文与实例构建

Python DSL 在用户写声明时就执行校验和表达式元数据推断，再把每次声明直接写进 Rust `PyIrBuilder`；本章追踪 decorator、作用域、句柄、完整路径和 payload 的边界。用户侧最小范式见[声明模型](../../../guide/components/core/01-declare.md)与[表达式](../../../guide/components/core/02-expressions.md)。

## 源码阅读表

| 源码（相对 `packages/fly_ruler`） | 阅读重点 |
| --- | --- |
| `python/fly_ruler_core/api/_definitions.py` | `@block`、`@system`、`ConfiguredBlockDefinition`、`SystemDefinition.build` 的调用与退出路径 |
| `python/fly_ruler_core/api/_declarations.py`、`_values.py` | 各类变量和方程声明、shape/dtype 推断、输入边界校验 |
| `python/fly_ruler_core/api/_resources.py`、`model/assets.py` | 资源值如何外置并留下引用 |
| `rust/src/ffi/builder.rs` | Rust thread-local 当前 builder、scope stack、重复名检查、IR 写入 |
| `rust/src/ffi/authoring.rs` | `PySignal` 表达式节点、块/子系统句柄及 Signal 真值判断 |
| `rust/src/ir/system.rs`、`interface.rs`、`port.rs`、`expr.rs` | 持久化声明结构与路径化表达式 |
| `examples/mainline/hybrid_system.py`、`examples/core/authoring.py` | 公开DSL、配置式定义与Signal/句柄的实际用法 |

## 调用链：从 decorator 到 Rust IR

```mermaid
flowchart LR
  A[Python @fr.system / @fr.block] --> B[SystemDefinition.build / block handle call]
  B --> C[PyIrBuilder scope stack]
  C --> D[fr.input/state/param/output/connect]
  D --> E[PySignal ExprNode + Rust SystemIr]
  E --> F[PyBlockHandle / PySubsystemHandle]
  F --> G[SystemDefinition.build 返回 ModelDeclaration]
  G --> H[compiler.prepare / ModelProgram]
  H --> I[compiler.compile / TargetProgram]
```

`@fr.block` 和 `@fr.system` 先包装声明回调，不在装饰时执行模型函数。顶层 `SystemDefinition.build("Root", ...)` 创建 builder 和独立资产收集作用域、进入 system 作用域、调用回调，正常返回时封口 Rust IR，并把源资产快照一并交付为 `ModelDeclaration`；嵌套系统调用则进入子系统作用域并返回 `PySubsystemHandle`。在 system/subsystem 回调中调用 `BlockDefinition("plant", ...)` 会开始块作用域、执行块回调并返回 `PyBlockHandle`。实例名是调用的第一个位置参数，所以 `Plant("plant")` 的完整状态路径形如 `Root.plant::x`。

Rust 的 `CURRENT_BUILDER` 是线程局部槽位。`begin_system` 设置它，`end_system` 清除它；声明函数通过 `_get_current_builder` 和 `_fr_*` 入口找到同一个 Rust 对象。`scope_stack` 决定此刻允许的声明种类和路径；嵌套 subsystem 临时保存父 `SystemIr`，在子回调完成后恢复父 IR 并插入子 IR。Python 端的 `BlockDefinition` 与 `SystemDefinition` 用异常清理作用域，并把失败标记到 builder，避免回调异常后意外编译半份声明。

## 即时检查、配置分支与表达式

校验分布在不同边界，声明并非只保存未经检查的调用，也不能假定所有错误都会等到同一次 Rust 诊断中汇总。Python `_values.py` 会归一化 0–2 维 shape、推断部分字面量 shape/dtype 并拒绝不规则嵌套序列；`fr.state`/`fr.dstate` 会检查默认初值是数值且 shape 相符；`fr.param` 要求给出 dim 或可推断的 default。资源声明会当场验证插值方式和网格/值 shape。`PyIrBuilder` 也即时拒绝非法作用域、空名/含 `.` 或 `::` 的局部名及父作用域重名。后续 Rust `check` 负责更完整的跨声明检查，某些 lowering/物化错误则会直接终止后续阶段。

配置对象通常由调用者先构造，Pydantic 在那里验证字段；`@fr.block(config=Config)` 还要求回调首参数精确标注为该类型。配置字段可在回调中用普通 Python 分支选择端口、维数、参数暴露和方程，因此结构分支在构建时已经固定；改配置结构后要重新 build/compile。配置值本身不是运行期信号，能否运行期覆盖取决于回调是否把值声明成 `fr.param` 或 `fr.input`。

`PySignal` 携带完整 path 或表达式 `ExprNode`。普通 Python 分支可根据配置或声明期常量选择结构，但不能对符号 Signal 做 `if signal:`；`PySignal.__bool__` 明确报错，应使用 `fr.math.where` / `if_else` 表达数值条件。`fr.output` 会在写入 builder 前执行 `as_signal` 和维数/类型推断。把表达式接到输入或导出系统输出时，FFI 可将复杂表达式 lowering 成合成 Expr block，使表达式依赖变为真实拓扑连线；这不是 Python lowering 后端生成器所做的算子方言翻译。

## 关键结构与不变量

- Rust `PyIrBuilder` 是唯一正在构造的 SystemIR；Python decorator/句柄负责作用域和便利访问，不维护并行 Python IR。
- 根名称来自 `SystemDefinition.build(instance_name, ...)`；块/子系统名在其父作用域唯一，完整 path 随实例层级固定。
- Block/Subsystem handle 暴露声明时生成的信号；表达式信号可能没有物理 path，只有被引用或落入连接/输出时才会 materialize 成实际依赖。
- 配置期 Python 分支决定结构；运行参数要显式声明为 `param`/`input` 才进入 runtime 向量。
- 声明收集器按元素数决定数组是否外置。状态、离散状态和参数的默认值只要含有非有限浮点数，就在进入 Rust 前作为数值资产保存，SystemIR 只记录引用。这样 JSON 计划不编码 NaN 或正负无穷，模型初始化与生成模块读取的是同一份数值。
- Builder 发生声明错误或回调异常后不可作为正常完成的模型编译，避免把残缺 IR 当成有效输入。

## 贯穿例子：一阶 plant 与父级接口

```python
import fly_ruler_core as fr


@fr.block
def Plant() -> None:
    x = fr.state("x", (1,))
    u = fr.input("u", (1,))
    gain = fr.param("gain", default=2.0)
    fr.dynamics({x: -gain * x + u})
    fr.output("position", x)


@fr.system
def System() -> None:
    command = fr.input("command", (1,))
    plant = Plant("plant")
    command >> plant.u
    fr.export(position=plant.position)


builder = System.build("Root")
```

`fr.input("command", ...)` 在根 system scope 写成根输入；`Plant("plant")` 进入 `Root.plant` 块 scope，状态、参数、输出得到诸如 `Root.plant::x` 的路径；`>>` 写一条从根输入到块输入的 `ConnectionIr`；`fr.export` 写 system output 及其源连接。调用 `compiler.prepare(builder)` 后，运行期 `model.p` 按完整路径暴露 gain。类似的真实模型见源码 `packages/fly_ruler/examples/mainline/hybrid_system.py`。

## 修改影响与窄回归

改变 decorator 参数约定或配置注解时同步 typing contract 和 `.pyi`；改变 shape/dtype inference 时检查字面量、数组和空维边界；改变 builder scope/path 时覆盖嵌套 subsystem、重名和失败清理；改变 Signal 节点或合成表达式块时继续检查 Rust IR、连接路由、codegen 与序列化。资源值若改变外置格式，还需同步声明收集器、`SourceAssets` 和 artifact 读写。

| 变更 | 最窄回归命令（在 `packages/fly_ruler/`） |
| --- | --- |
| decorator 调用、作用域清理与句柄 | `just test-python-one tests/core/test_declaration_definitions.py` |
| 字面量 shape/dtype 推断 | `just test-python-one tests/core/test_declaration_inference.py` |
| 嵌套系统、表达式连接与路径 | `just test-python-one tests/core/test_subsystem_expressions.py` |
| Rust builder/IR 规则 | `just _test-rust` |

## 相关页面

- [声明与 IR](02-declaration-ir.md)：IR 的类型和路径模型
- [检查、布局与执行计划](08-plan-pipeline.md)：builder 如何转成可执行编译计划
- [扩展 core](../core/06-extending.md)：扩展 DSL 与符号操作的变更清单
- [声明模型用户手册](../../../guide/components/core/01-declare.md)：配置、块实例与变量声明
- [表达式用户手册](../../../guide/components/core/02-expressions.md)：Signal 数学与条件表达式
