# `auto_expr_block` 专题：System 表达式如何成为可调度 Block

本文档解释 `fly_ruler_core` 如何在声明期把 System 层的 Signal 表达式转换为普通 Block、Port 和 Connection，以及统一 SystemIR 信号查询、元数据校验、嵌套 subsystem 路径和运行时调度之间的关系。本文面向 core 维护者；用户通常只需要正常使用 `fr.export()`、`fr.connect()` 或 `>>`。

## 1. 为什么需要 `auto_expr_block`

FlyRuler 的最小计算单元是 Block。Block 可以拥有 `output_exprs`、`dynamics`、`next_step` 和 `effects`，System 只负责容纳 Block/subsystem、暴露端口和描述连接，本身没有执行表达式的阶段。

因此下面两个 System 层表达式不能只保存为一条普通连接：

```python
fr.export(total_force=aero.force + engine.force)
(controller.command * gain) >> actuator.command
```

普通 Connection 只能表达“一个物理 source port 连接到一个 physical destination port”，不能表达 `add`、`mul`、`vector` 或其它计算。`auto_expr_block()` 会把表达式物化为匿名 Expr Block，使计算重新落入 Block 执行模型。

概念上的转换如下：

```text
fr.export(total_force=aero.force + engine.force)

                         ┌───────────────────────────┐
aero::force ───────────▶ │ Root._expr_total_force_1  │
                         │   in0 + in1 → out         │ ─────────▶ Root::total_force
engine::force ─────────▶ │                           │
                         └───────────────────────────┘
```

匿名 Expr Block 与用户声明的 Block 没有运行时特权：它同样参与 materialize、routing、dependency analysis、schedule、Phase 1/Phase 2 分类和 codegen。

## 2. 哪些位置会触发自动物化

三类 API 对表达式的处理不同：

| 声明位置 | 简单物理 Signal | 复杂表达式 |
| --- | --- | --- |
| Block 内 `fr.output()` | 写入 `BlockIr.output_exprs` | 直接写入 `BlockIr.output_exprs` |
| System 内 `fr.export()` | 创建 source → system output connection | 创建 Expr Block，再连接 Expr output → system output |
| System 内 `fr.connect()` / `>>` | 创建 source → destination connection | 创建 Expr Block，再连接 Expr output → destination |

Block 已经是计算单元，所以 Block 内部表达式无需再套一层匿名 Block。System 没有表达式执行入口，因此 System 输出和 connection source 中的复杂表达式必须物化。

`fr.export()` 使用 `is_simple_identity_ref()` 判断表达式是否只是一个物理 Signal 的透传引用。identity 引用直接连接，不创建 `_expr_` Block。`fr.connect()` 则根据 source Signal 是否具有空 path 且 kind 为 `expr`/`const` 判断是否需要物化。

## 3. 声明期的数据形态

Python 中看到的 `Signal` 实际是 Rust `PySignal` 的别名。Signal 运算不会计算数值，而是在 Rust 中构造 `ExprNode`：

```python
total = aero.force + engine.force
```

其简化表达式结构为：

```text
Signal(kind=Expr, path="", dim=Vector(3), expr=
  Expr(op="add", shape=Vector(3), args=[
    Signal(kind=Output, path="Root.aero::force", dim=Vector(3)),
    Signal(kind=Output, path="Root.engine::force", dim=Vector(3)),
  ])
)
```

外层 `Signal(kind=Expr, path="")` 是表达式句柄；真正的物理依赖位于内部树。`collect_signal_refs()` 遇到非物理 wrapper 时继续递归，遇到带非空绝对 path 的物理 Signal 时记录其 path、dim 和 dtype。

物理 Signal 的绝对 path 是身份，ExprNode 中的 dim/dtype 是一致性证据，不是声明事实源。声明事实源始终是当前 `SystemIr`。

## 4. `IrSignalIndex`：统一的 SystemIR 查询入口

`SystemIr::signal_index()` 构建 `IrSignalIndex`，递归收集当前 SystemIR 树中的所有物理信号：

- system input/output；
- Block input/output；
- continuous state；
- discrete state；
- parameter；
- 任意深度、已经完成声明的 subsystem 内部端口。

索引值是轻量 `SignalMetadata`：

```rust
pub struct SignalMetadata {
    pub path: String,
    pub name: String,
    pub kind: SignalKind,
    pub dim: Dimension,
    pub dtype: DType,
    pub unit: String,
    pub description: String,
    pub manifold: Option<Manifold>,
}
```

索引故意不复制 parameter default、expression tree 或 resource payload。它只负责物理信号身份和连接所需元数据，避免查询大参数或插值表数据。

`IrSignalIndex` 提供 `get(path)`、`contains(path)`、`paths()`、`duplicate_paths()` 和 `is_duplicate(path)`。compiler checker 同样使用该索引完成连接路径检查、dim/dtype 兼容检查、表达式引用检查和重复绝对 path 检查，避免 lowering 与 checker 各自维护不同的“什么是已知信号”规则。

索引是当前 IR 的轻量快照，不存放在序列化 schema 中，也不跨声明操作缓存。每次创建 synthetic Block 时从当时的 `builder.ir` 构建新索引，因此刚声明的 Block、端口和刚完成的 subsystem 都可见，并且不需要维护易失效的增量缓存。静态 checker 则针对待检查的 flat IR 构建一次索引，并在各检查 pass 之间共享。

## 5. 完整 lowering 流程

### 5.1 确定名称和当前作用域

`PyIrBuilder::next_expr_name()` 使用全局递增计数器生成本次 builder 内唯一的局部名：

```text
_expr_<hint>_<counter>
```

System output 使用 output name 作为 hint，例如 `_expr_total_force_3`；expression connection 使用 `connect`，例如 `_expr_connect_4`。

builder 把当前 `scope_path` 显式传入 `auto_expr_block()`。合成 Block 从创建时就具有最终路径：

```text
Root._expr_total_force_3
Root.wind._expr_uvw_7
Root.guidance.inner._expr_command_9
```

旧实现先在 `Root` 下创建匿名 Block，再在注册时替换 Block、Port、Connection 和 expression 中的路径。当前实现不再进行二次字符串重写。

### 5.2 收集并排序物理依赖

`collect_signal_refs()` 遍历完整 ExprNode 树，将依赖按绝对 path 放入 `BTreeMap`。排序保证同一个表达式在不同运行中得到稳定的 `in0/in1/...` 编号和稳定 JSON。

同一路径可能在表达式中出现多次，例如 `x * x + x`。匿名 Block 只生成一个 input port，但每次出现携带的 dim/dtype 都必须与 IR 声明一致。

### 5.3 查询与校验 source metadata

对每个物理 source path，lowering 依次检查：

1. path 是否重复声明；
2. path 是否存在于 `IrSignalIndex`；
3. 表达式中每次引用的 dim/dtype 是否与 IR 声明相同。

检查失败立即返回 `FlyRulerError`，`fr.export()` 或 `fr.connect()` 在模型声明期间终止，不会把半个 synthetic Block 写入 IR，也不会回退到 `Scalar/Float/Euclidean`。

### 5.4 创建 synthetic inputs

每个依赖生成一个 `SyntheticExprInput`：

```rust
pub struct SyntheticExprInput {
    pub source_path: String,
    pub port: PortIr,
}
```

其中 `source_path` 是原物理信号路径，`port.path` 是匿名 Block 的本地输入路径。例如：

```text
source_path = Root.aero::force
port.path   = Root._expr_total_force_3::in0
```

synthetic input 继承 source 的 dim、dtype、unit、description 和 manifold。连接来源不再编码到 description；description 仍是纯展示元数据。

### 5.5 替换表达式引用

`substitute_signal_refs()` 使用 path map 将表达式中的物理引用改写为匿名 Block input：

```text
Root.aero::force   → Root._expr_total_force_3::in0
Root.engine::force → Root._expr_total_force_3::in1
```

替换后的 Signal kind 固定为 `Input`，使 `BlockInterface::from_block_ir()` 能通过匿名 Block input path 判断 output 是 input-dependent。函数也会递归进入空 path 的 Expr wrapper；如果只克隆 wrapper 而不递归，内部物理路径就不会被替换，output 会被错误分类为 state-dependent。

### 5.6 确定 synthetic output metadata

匿名 Block 只有一个名为 `out` 的 output。其 dim/dtype 从替换后的顶层 ExprNode 获取：

- `Signal` 使用自身 dim/dtype；
- `Literal` 使用 shape/dtype；
- `Expr` 要求同时具有 `shape` 和 `dtype`。

无法确定时返回 `missing_expression_metadata`。这里同样没有 Scalar fallback，因为错误的 output shape 会污染 connection check、vector layout 和生成代码。

synthetic `out` 是内部 Euclidean output，unit/description 为空；最终 system output 或 destination port 仍保留用户显式声明的公共元数据，connection checker 负责验证两端 dim/dtype 兼容。纯常量表达式不会生成 synthetic input，其 output 会自然分类为不依赖输入的 output。

### 5.7 生成 `BlockIr` 和显式 connections

`synth_to_block_ir()` 将 `SyntheticExprBlock` 转换为普通 `BlockIr`：

```text
BlockIr {
  type_id: "Expr",
  inputs:  { "in0": ..., "in1": ... },
  outputs: { "out": ... },
  output_exprs: { "out": substituted_expression },
}
```

每个 `SyntheticExprInput` 同时生成明确的 source connection：

```text
Root.aero::force   → Root._expr_total_force_3::in0
Root.engine::force → Root._expr_total_force_3::in1
```

builder 注册匿名 Block 后，再生成最终 destination connection：

```text
Root._expr_total_force_3::out → Root::total_force
```

整个计算由标准 IR 元素表达，不依赖 description 解析、proxy hack 或运行时特殊分支。

## 6. 嵌套 subsystem 为什么能够正确工作

进入 subsystem 时，`PyIrBuilder` 暂存父 `SystemIr`，并把当前 `builder.ir` 替换为新的 child `SystemIr`。因此 child 内的表达式只能直接查询：

- child 自己的 system input；
- child 内已经声明的 Block；
- child 内已经完成的更深层 subsystem。

父系统信号不会隐式穿透作用域；需要先暴露为 child system input。这保证 subsystem 边界仍由显式连接表达。

结束 subsystem 时，child IR 被插入父 IR 的 `subsystems` map，返回的 `PySubsystemHandle` 使用完整 path，例如 `Root.wind::uvw`。父系统随后构造 `wind.uvw + bias` 时，父 IR 的递归 `IrSignalIndex` 可以找到该 subsystem output 的 Vector metadata，并正确生成父作用域下的 Expr Block。

这也是此前 Vector→Scalar 缺陷的根因：旧查询只扫描父 IR 的根端口和根 Block，没有递归进入 `subsystems`，查不到 `Root.wind::uvw` 后静默创建 Scalar input。当前实现用统一递归索引并禁止 fallback，从结构上消除了该错误路径。

## 7. 编译与运行时行为

模型声明完成后，匿名 Expr Block 与普通 Block 一起进入编译管线：

```text
SystemIR
  → check::validate
  → materialize::materialize
  → RoutingTable
  → VectorLayout
  → ExecutionSchedule
  → ExecutionPlan / BlockProgram
  → NumPy, CasADi 或 JAX codegen
```

替换后的 output expression 引用了 synthetic inputs，因此 `output_source()` 将其分类为 `OutputSource::Input`。schedule 会依据 source → synthetic input 和 synthetic output → destination 两组边安排执行顺序，codegen 将匿名 Block 生成为普通 Phase 2 block function。

`auto_expr_block()` 只改变模型的结构表示，不包含 NumPy、CasADi 或 JAX 分支。三个后端消费同一个 `BlockProgram`，所以 lowering 结果天然保持后端一致。

匿名 Block 会出现在 System JSON 和 fr_graph 拓扑中；`include_exprs=False` 只省略表达式 payload，不会删除匿名 Block、端口或连接。前端可以把 `type_id == "Expr"` 的节点显示为 mini node，但不能在读取拓扑时丢弃其连接语义。

## 8. 声明期错误诊断

`auto_expr_block()` 使用以下稳定错误码：

| 错误码 | 含义 | 常见原因 |
| --- | --- | --- |
| `flyruler::lower::unknown_expression_signal` | expression 引用的物理 path 不在当前 IR | 复用了另一个 builder 的 Signal，或缺少 subsystem input |
| `flyruler::lower::ambiguous_expression_signal` | 同一绝对 path 被声明多次 | IR 构造错误或重复 system port |
| `flyruler::lower::expression_signal_metadata_mismatch` | ExprNode dim/dtype 与 IR 声明不同 | 使用 stale Signal handle，或错误地复用了同 path 的旧 Signal |
| `flyruler::lower::missing_expression_metadata` | synthetic output shape/dtype 无法确定 | 自定义低层 expression 没有声明 shape/dtype |

这些 `FlyRulerError` 通过现有 PyO3 error conversion 使用 miette 渲染为 Python `ValueError`，包含错误码、上下文和 help。错误发生在 `RootSystem(name="Root")` 的 tracing 过程中，而不是延迟到 codegen 或首次仿真。

例如，复用旧 builder 的 Signal 会立即失败：

```python
captured = {}


@fr.system
def First():
    captured["u"] = fr.input("u", ())


First(name="Root")


@fr.system
def Second():
    fr.export(y=captured["u"] + 1.0)


Second(name="Root")  # unknown_expression_signal
```

## 9. 如何检查生成结果

编译 artifact 中的轻量 System JSON 可以检查匿名 Block 和连接，而不导出完整 expression payload：

```python
import json

model = fr.Compiler().compile(builder)
schema = json.loads(model.artifact.file(fr.ArtifactFile.SYSTEM_IR).read_text())

print(schema["blocks"].keys())
print(schema["connections"])
```

完整 expression 不属于公开 serializer；需要检查 lowering 细节时使用 Rust/compiler 单元测试和压缩 plan artifact。

检查时应验证以下不变量：

1. synthetic Block 路径属于表达式所在 System/subsystem；
2. 每个 `inN` 恰好有一条 incoming connection；
3. source 和 synthetic input 的 dim/dtype 一致；
4. output expression 只引用 block-local `inN`，不再引用外部物理 path；
5. synthetic `out` 与最终 destination 存在显式 connection；
6. identity export/connect 不创建匿名 Block。

## 10. 限制与非目标

- `auto_expr_block()` 不做全局 DAG/CSE。同一个公共子表达式出现在多个 System 表达式中时仍会生成多个匿名 Block；后续 Python codegen 只会在同一个 materialized Block、同一 phase/slice 内通过稳定语义 fingerprint 生成 SSA 临时变量，不跨 synthetic Block 合并。
- 它不解决真实代数环。匿名 Block 只是显式化计算依赖，schedule 仍会按当前 Block 粒度检测环。
- 它只查询物理 Signal。Resource 使用独立 resource IR 和 checker，不进入 `IrSignalIndex`。
- 它不把巨大 literal 自动转换为 resource/parameter payload；大数据外挂属于 payload registry/codegen 资产机制。
- synthetic output 当前是 Euclidean output port；SO3 manifold 语义属于 continuous state，不由普通表达式 output 声明。
- 匿名 Block 名称用于稳定调试和展示，不属于用户应依赖的公共模型路径；用户访问模型变量仍应使用显式声明的完整路径。

## 11. 维护与回归要求

修改 expression authoring、SignalKind、SystemIR 端口、subsystem tracing、checker path lookup 或 Block output classification 时，应至少覆盖：

- 根系统 vector expression；
- matrix expression；
- 两层嵌套 subsystem output 参与父表达式；
- expression source 连接到 Block/subsystem input；
- identity export/connect 不产生匿名 Block；
- unknown/stale Signal 声明期诊断；
- duplicate path diagnostic；
- NumPy、CasADi、JAX 至少一个共同表达式结果。

当前主要回归位于 Rust `ir::query`、`compiler::lower`、`compiler::check` 测试和 `python/tests/test_subsystem_expressions.py`。提交前运行：

```bash
just check
just test
just pre-commit
```

## 12. 代码入口

- `src/ir/query.rs`：`SignalMetadata`、`IrSignalIndex` 和递归收集。
- `src/compiler/lower.rs`：依赖收集、元数据校验、引用替换、synthetic IR 生成。
- `src/ffi/builder.rs`：触发条件、当前 scope、匿名 Block 注册和最终 destination connection。
- `src/compiler/check/`：复用 `IrSignalIndex` 的静态检查。
- `src/ir/analysis.rs`：output dependency classification。
- `src/compiler/materialize.rs`：匿名 Block 进入标准 topology 的过程。
