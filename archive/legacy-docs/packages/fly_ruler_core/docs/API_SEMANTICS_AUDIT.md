# FlyRuler 建模 API 语义审计报告

> 目标：梳理 `override_expr_meta`、`is_simple_identity_ref`、`identity` op、`fr_output`、`fr_system_output` 等符号的关系，明确 API 的 intended behavior，为后续重构提供依据。
>
> 范围：仅分析语义，不修改代码。

---

## 目录

1. [核心概念与层次结构](#1-核心概念与层次结构)
2. [PySignal 的双重身份](#2-pysignal-的双重身份)
3. [端口声明函数的语义](#3-端口声明函数的语义)
4. [表达式处理的三个场景](#4-表达式处理的三个场景)
5. [identity op 的历史与现状](#5-identity-op-的历史与现状)
6. [override_expr_meta 的作用与问题](#6-override_expr_meta-的作用与问题)
7. [is_simple_identity_ref 的语义错位](#7-issimpleidentityref-的语义错位)
8. [常量处理的维度推断问题](#8-常量处理的维度推断问题)
9. [发现的设计矛盾汇总](#9-发现的设计矛盾汇总)
10. [推荐的 API 规范](#10-推荐的-api-规范)

---

## 1. 核心概念与层次结构

### 1.1 三层建模体系

```
用户代码层
    │
    ├── @fr.block 装饰的函数 ──→ BlockDefinition ──→ 在 system 内调用时实例化
    │                                 │
    │                                 └── 声明 input/state/param/output/dynamics/...
    │                                     写入当前 BlockIr 的对应字段
    │
    ├── @fr.system 装饰的函数 ──→ SystemDefinition
    │         │
    │         ├── 顶级调用（无父 builder）──→ 创建新 PyIrBuilder，执行后返回 builder
    │         │
    │         └── 嵌套调用（在 system/subsystem 内）──→ begin_subsystem / end_subsystem
    │                 返回 PySubsystemHandle（类似 BlockHandle，提供端口访问）
    │
    └── 声明函数（fr.input, fr.output, fr.connect 等）
            │
            └── 通过 TLS 的 CURRENT_BUILDER 直接写入 Rust 侧的 SystemIr
```

### 1.2 System vs Block 的本质区别

| 维度 | Block | System |
|------|-------|--------|
| 是否有计算逻辑 | ✅ 有（output_exprs, dynamics, next_step, constraints, effects） | ❌ 无 |
| 输出语义 | `output("y", expr)` → 表达式计算产生输出 | `outputs(y=sig)` → 代理/透传内部信号 |
| 输入语义 | 声明 input 端口，由 connect 提供值 | 声明 system_input 端口，对外暴露 |
| IR 存储 | `BlockIr { inputs, states, outputs, output_exprs, dynamics, ... }` | `SystemIr { system_inputs, system_outputs, connections, blocks, subsystems }` |

**关键洞察**：System 的输出本质上是"代理端口"（proxy port）——它不产生计算，只是将内部某个信号暴露给外部。这是 System 与 Block 的根本区别。

### 1.3 Subsystem 的语义

Subsystem 在声明阶段是一个独立的 `SystemIr`，被存入父 `SystemIr.subsystems`。在编译阶段，subsystem 应该被 flatten（展开）为 proxy port + connection + block。但从当前代码来看，`subsystems` 在 IR 中被保留为独立结构，编译时由 `materialize.rs` 处理。

当前设计的一个潜在问题：subsystem 的 `system_outputs` 和 block 的 `output_exprs` 在编译路径上处理方式不同，但用户视角下两者都是"输出"。这种底层区分对用户不透明，可能导致意外的行为差异。

---

## 2. PySignal 的双重身份

### 2.1 PySignal 结构

```rust
#[pyclass(name = "PySignal")]
pub struct PySignal {
    name: String,        // 端口名或 op 名
    path: String,        // 完整路径（如 "Root.plant::y"），表达式为空
    kind: SignalKind,    // input/state/output/expr/const/...
    dim: Dimension,      // Scalar/Vector/Matrix
    dtype: DType,        // Float/Bool
    unit: String,
    description: String,
    expr: Option<Box<ExprNode>>,  // 表达式的内部表示
    expr_id: Option<String>,      // 唯一表达式 ID
    default_value: Option<Value>,
    manifold: Option<Manifold>,
}
```

### 2.2 两种形态

**形态 A：物理信号（Physical Signal）**
- `path` 非空（如 `"Root.plant::y"`）
- `kind` 为 `Input`/`State`/`DiscreteState`/`Param`/`Output`/`SystemInput`
- `expr` 通常为 `None`
- 代表一个真实的端口，有固定的路径和维度

**形态 B：表达式（Expression）**
- `path` 为空
- `kind` 为 `Expr` 或 `Const`
- `expr` 为 `Some(Box<ExprNode>)`，内含递归表达式树
- 代表一个计算表达式，没有固定端口位置

### 2.3 形态转换

```
物理信号 ──to_expr_node()──→ ExprNode::Signal { path="...", signal_kind=..., expr=None }

表达式 ──to_expr_node()──→ ExprNode::Signal { path="", signal_kind=Expr/Const, expr=Some(...) }
    │
    └── 内部 expr 可以是：
        ├── ExprNode::Expr { op="add", args=[...], shape=..., dtype=... }  ← 算术表达式
        ├── ExprNode::Literal { value=... }                                ← 常量字面量
        ├── ExprNode::Signal { path="...", ... }                           ← 嵌套物理信号引用
        └── ExprNode::Resource { ... }                                     ← 资源引用
```

### 2.4 expr() 函数的行为

```rust
#[pyfunction(name = "expr")]
pub fn expr_py(op, args, kwargs) -> PyResult<PySignal> {
    // 从 kwargs 中提取 shape 和 dtype（特殊处理）
    // 其余 kwargs 作为表达式参数
    // 创建 ExprNode::Expr { op, args, kwargs, shape, dtype }
    // 包装为 PySignal { kind=Expr, path="", dim=shape.unwrap_or(Scalar), ... }
}
```

**关键行为**：
- `expr("const", value)` → 创建 Const 信号，dim 默认为 `Scalar()`（因为 shape 参数为 None）
- `expr("add", a, b)` → 创建 Expr 信号，dim 默认为 `Scalar()`
- `expr("add", a, b, shape=(3,), dtype="Float")` → dim 为 `Vector(3)`，dtype 为 `Float`

**问题**：`shape` 和 `dtype` 是可选参数，默认值 `Scalar()` 和 `Float`。这意味着表达式信号的维度信息经常是错误的（用户不传入 shape 时）。

---

## 3. 端口声明函数的语义

### 3.1 所有声明函数一览

| 函数 | 作用域 | 接收参数 | 写入位置 | 返回值 |
|------|--------|----------|----------|--------|
| `fr.input(name, dim)` | system / block | name, dim, dtype, unit, desc | `ir.system_inputs` / `blk.inputs` | PySignal |
| `fr.state(name, dim)` | block | name, dim, manifold, dtype, ... | `blk.states` | PySignal |
| `fr.dstate(name, dim)` | block | name, dim, dtype, ... | `blk.discrete_states` | PySignal |
| `fr.param(name, dim)` | block | name, dim, default, dtype, ... | `blk.params` | PySignal |
| `fr.output(name, value, dim=...)` | block | name, value, dim, dtype, ... | `blk.outputs` + `blk.output_exprs` | PySignal |
| `fr.dynamics({x: expr})` | block | mapping: Signal → expr | `blk.dynamics` | None |
| `fr.next_step({d: expr})` | block | mapping: Signal → expr | `blk.next_step` | None |
| `fr.constrain({x: expr})` | block | mapping: Signal → expr | `blk.constraints` | None |
| `fr.effects(**items)` | system / block | name → expr | Block effect 写入 `blk.effects`；System effect 降为局部 synthetic `Effect` Block | None |
| `fr.connect(src, dst)` | system | src_signal, dst_signal | `ir.connections` | None |
| `fr.export(**items)` | system | name → value | `ir.system_outputs` + connections | dict |

### 3.2 output() 的语义

```python
def output(name, value, *, dim, dtype="Float", unit="", description=""):
    sig = _as_signal(value)  # 非 PySignal → expr("const", value)
    return _fr_output(
        name, sig, dim=dim, dtype=dtype, unit=unit, description=description
    )
```

Rust 侧 `fr_output`：
```rust
fn fr_output(name, signal, dim, dtype, unit, description) {
    let expr_node = signal.to_expr_node();                    // 1. 提取 ExprNode
    let expr_node = override_expr_meta(expr_node, dim, dtype); // 2. 覆盖 shape/dtype
    // 3. 创建 PortDecl 写入 blk.outputs
    // 4. 将 expr_node 写入 blk.output_exprs
    // 5. 返回代表输出端口的 PySignal
}
```

**语义**：Block 的输出是一个**计算定义**。用户声明"这个输出端口的名字叫 y，它的值由这个表达式计算得到，维度是 dim"。表达式可以是物理信号引用（透传）、算术表达式、或常量。

`override_expr_meta` 的作用：用户显式声明的 dim/dtype 具有最高优先级，覆盖表达式自身的推断值。这是合理的——用户最清楚输出应该是什么维度。

### 3.3 outputs() 的语义

```python
def outputs(**items):
    for name, value in items.items():
        sig = value if isinstance(value, PySignal) else _as_signal(value)
        result[name] = _fr_system_output(
            name,
            sig,
            dim=sig.dim,  # ← 从 sig 自动推断！
            dtype=sig.dtype,
            unit=sig.unit,
            description=sig.description,
        )
    return result
```

Rust 侧 `fr_system_output`：
```rust
fn fr_system_output(name, signal, dim, dtype, unit, description) {
    let expr_node = signal.to_expr_node();
    let expr_node = override_expr_meta(expr_node, dim, dtype);  // ← 用 sig.dim/sig.dtype 覆盖

    // 判断是否为简单引用
    if !is_simple_identity_ref(&expr_node) {
        // 复杂表达式 → 创建 auto_expr_block + connection
    } else if let Some(src_path) = expr_node.signal_path() {
        // 简单引用 → 直接 connection
    }

    // 写入 ir.system_outputs
}
```

**语义**：System 的输出是一个**代理声明**。用户声明"系统的输出 y 等于这个值"。

如果值是复杂表达式，系统自动创建一个匿名的 Expr Block 来计算该表达式，然后将 Block 的输出连接到系统输出端口。

如果值是简单信号引用，直接建立 connection。

---

## 4. 表达式处理的三个场景

### 4.1 场景一：Block 输出（fr.output）

```python
@fr.block
def MyBlock():
    x = fr.state("x", (3,))
    u = fr.input("u", (3,))
    fr.output("y", x + u, dim=(3,))  # 表达式直接存入 blk.output_exprs
```

处理流程：
1. `x + u` 触发 `PySignal.__add__` → `make_expr_signal("add", [x, u])`
2. `output()` 调用 `_as_signal(x+u)` → 已经是 PySignal，不变
3. `_fr_output()` 接收 signal，提取 `expr_node`
4. `override_expr_meta(expr_node, Vector(3), Float)` → 覆盖 shape/dtype
5. 写入 `blk.outputs["y"] = PortDecl { ... }`
6. 写入 `blk.output_exprs["y"] = expr_node`

**特点**：表达式**不创建 auto_expr_block**，直接存入 block 的 output_exprs。运行时由 `eval_outputs()` 求值。

### 4.2 场景二：System 输出（fr.export）

```python
@fr.system
def MySystem():
    u = fr.input("u", (3,))
    plant = PlantBlock(name="plant")
    fr.connect(u, plant.u)
    return fr.export(y=plant.y + u)  # 表达式 → 创建 auto_expr_block
```

处理流程：
1. `plant.y + u` → PySignal（expr，path 为空）
2. `outputs()` 中 `sig = plant.y + u`
3. `_fr_system_output("y", sig, dim=sig.dim=Scalar(), ...)`
4. `expr_node = sig.to_expr_node()` → `ExprNode::Signal { kind=Expr, expr=Some("add"), dim=Scalar }`
5. `override_expr_meta(expr_node, Scalar, Float)` → 无意义覆盖（相同值）
6. `is_simple_identity_ref(&expr_node)` → false（是 add 表达式）
7. 创建 `auto_expr_block("_expr_y", expr_node, ir)` → SyntheticExprBlock
8. `register_synthetic_block()` → 写入 `ir.blocks`
9. 创建 connection：`"Root._expr_y::out" → "Root::y"`
10. 写入 `ir.system_outputs`

**特点**：表达式**必须创建 auto_expr_block**，因为 System 本身没有计算逻辑。运行时这个 Expr Block 像普通 Block 一样被调度执行。

### 4.3 场景三：Connect（fr.connect / >>）

```python
fr.connect(plant.y + u, dst.u)  # 表达式 → 创建 auto_expr_block
```

处理流程：
1. `plant.y + u` → PySignal（expr，path 为空）
2. `_fr_connect(src, dst)`
3. `src_path.is_empty()` → true
4. `src_expr_node = Some(expr_node)`
5. 创建 `auto_expr_block("_expr_connect", expr_node, ir)`
6. `register_synthetic_block()`
7. 创建 connection：`"Root._expr_connect::out" → dst_path`

**特点**：与 System 输出类似，表达式必须创建 auto_expr_block。

### 4.4 三个场景对比

| 场景 | 表达式处理 | 是否创建 auto_expr_block | dim/dtype 来源 |
|------|-----------|------------------------|---------------|
| Block output | 存入 `blk.output_exprs` | ❌ | 用户显式传入（必填） |
| System output | 分析后决定 | 复杂表达式：✅；简单引用：❌ | `sig.dim/sig.dtype`（自动推断） |
| Connect | 总是创建 | ✅ | 不声明（由表达式自身携带） |

---

## 5. identity op 的历史与现状

### 5.1 历史背景

旧架构中，Python 侧用 `expr("identity", sig, shape=dim, dtype=dtype)` 来包装信号。目的是：
1. 将物理信号转换为表达式形式
2. 同时覆盖 shape/dtype 元数据

例如：
```python
# 旧方式
fr.output("y", expr("identity", plant.y, shape=(3,), dtype="Float"))
```

### 5.2 当前状态

新架构中，这被 `override_expr_meta` 取代：
```python
# 新方式
fr.output("y", plant.y, dim=(3,), dtype="Float")
```

Rust 侧直接在 ExprNode 上修改 shape/dtype，不需要额外的 op 包装。

### 5.3 identity 仍然存在的位置

| 位置 | 角色 | 状态 |
|------|------|------|
| `src/ir/ops.rs:55-60` | OpRegistry 中的 Builtin op | 应删除 |
| `src/ffi/builder.rs:1091-1095` | `is_simple_identity_ref` 中的兼容检测 | 应删除 |
| `python/fly_ruler_core/core/runtime/evaluator.py:86` | 运行时求值器中的特殊处理 | 应删除 |
| `src/ir/analysis.rs:129` | 测试中的使用 | 应更新 |

### 5.4 identity 的语义问题

identity 作为 op 没有独立的语义意义。它的行为是"返回第一个参数不变"。在数学表达式中，identity 是一个空操作：

```
identity(x) ≡ x
identity(identity(x)) ≡ x
identity(add(a, b)) ≡ add(a, b)
```

如果 identity 出现在表达式树中，它不改变任何计算结果，只会增加求值开销和代码复杂度。

它的存在理由（覆盖 shape/dtype）已被 `override_expr_meta` 完全取代。保留它只会造成混淆。

---

## 6. override_expr_meta 的作用与问题

### 6.1 当前实现

```rust
fn override_expr_meta(node: ExprNode, dim: Dimension, dtype: DType) -> ExprNode {
    match node {
        // Expr 变体：覆盖 shape 和 dtype 字段
        ExprNode::Expr { op, args, kwargs, shape: _, dtype: _, expr_id } => {
            ExprNode::Expr { op, args, kwargs, shape: Some(dim), dtype: Some(dtype), expr_id }
        }
        // Signal 变体：覆盖 dim 和 dtype 字段
        ExprNode::Signal { name, path, signal_kind, dim: _, dtype: _, unit, description, expr, expr_id } => {
            ExprNode::Signal { name, path, signal_kind, dim, dtype, unit, description, expr, expr_id }
        }
        // 其他变体：不变
        other => other,
    }
}
```

### 6.2 使用场景

**场景 A：fr_output（Block 输出）**
```rust
let expr_node = signal.to_expr_node();
let expr_node = override_expr_meta(expr_node, dim, dtype);  // dim/dtype 来自用户显式声明
```
→ **合理**：用户显式声明的元数据具有最高优先级。

**场景 B：fr_system_output（System 输出）**
```rust
let expr_node = signal.to_expr_node();
let expr_node = override_expr_meta(expr_node, dim, dtype);  // dim/dtype 来自 sig.dim/sig.dtype
```
→ **冗余**：`sig.to_expr_node()` 已经包含了 `sig.dim` 和 `sig.dtype`。覆盖后的值与原始值相同。

### 6.3 问题分析

在 `fr_system_output` 中，`override_expr_meta` 的调用是多余的。因为：

1. 如果 signal 是物理信号 → `to_expr_node()` 返回的 `Signal` 变体的 dim/dtype 就是 `sig.dim/sig.dtype`
2. 如果 signal 是表达式 → `to_expr_node()` 返回的 `Signal` 变体的 dim/dtype 也是 `sig.dim/sig.dtype`
3. 如果 signal 的 `expr` 内部有嵌套的 `Expr` 变体 → `override_expr_meta` 只覆盖顶层 `Signal` 的 dim/dtype，不影响内部的 `Expr.shape/Expr.dtype`

唯一的例外：如果 signal 是一个 `Expr` 变体（即 `kind == "expr"` 且 `expr` 为 None）——但这种情况在当前代码中不会发生，因为所有表达式信号都有 `expr = Some(...)`。

---

## 7. is_simple_identity_ref 的语义错位

### 7.1 当前实现

```rust
fn is_simple_identity_ref(node: &ExprNode) -> bool {
    match node {
        // 情况 A：物理信号，无嵌套 expr
        ExprNode::Signal { signal_kind, expr: None, .. } => {
            signal_kind.is_physical()
        }
        // 情况 B：Output/Expr Signal，有嵌套 expr → 递归检查
        ExprNode::Signal { signal_kind, expr: Some(inner), .. } => {
            if *signal_kind == SignalKind::Output || *signal_kind == SignalKind::Expr {
                return is_simple_identity_ref(inner);
            }
            false
        }
        // 情况 C：identity op 包装 → 递归（遗留兼容）
        ExprNode::Expr { op, args, kwargs, .. } => {
            op == "identity"
                && args.len() == 1
                && kwargs.is_empty()
            && is_simple_identity_ref(&args[0])
        }
        _ => false,
    }
}
```

### 7.2 命名的误导性

函数名 `is_simple_identity_ref` 暗示："这是一个简单的 identity 引用"。

但实际语义是："这个表达式等价于一个直接物理信号引用（不需要创建 auto_expr_block）"。

情况 A 和 B 与 "identity" 毫无关系。情况 C（identity op）才是名称所暗示的，但它是历史遗留。

### 7.3 逻辑的复杂性

为什么需要递归检查嵌套的 `Signal.expr`？

考虑这个 case：
```python
@fr.block
def MyBlock():
    x = fr.state("x", (3,))
    fr.output("y", x, dim=(3,))  # x 的 PySignal.kind = State
```

`x` 的 `to_expr_node()` 返回：
```rust
ExprNode::Signal { signal_kind=State, expr=None, path="Root.MyBlock::x", ... }
```
→ `is_simple_identity_ref` 返回 true（情况 A）

再看另一个 case：
```python
@fr.system
def MySystem():
    plant = PlantBlock(name="plant")
    return fr.export(y=plant.y)  # plant.y 的 PySignal.kind = Output
```

`plant.y` 的 `to_expr_node()` 返回：
```rust
ExprNode::Signal {
    signal_kind=Output,
    expr=Some(Box::new(ExprNode::Signal { signal_kind=Output, expr=None, path="Root.plant::y" })),
    path="",  // 因为 plant.y 是通过 BlockHandle.__getattr__ 获取的
    ...
}
```

这里嵌套了一层 `expr`。`is_simple_identity_ref` 会递归检查内层 → 返回 true。

**问题**：为什么 `plant.y` 会有嵌套的 `expr`？

看 `PyBlockHandle.__getattr__`：
```rust
fn __getattr__(&self, name: &str) -> PyResult<PySignal> {
    self.__getitem__(name)  // 从 self.signals 中获取
}
```

`self.signals` 是在 `end_block()` 时从 `builder.current_signals` 复制的。这些信号是声明时创建的，它们的 `expr` 字段取决于创建方式。

实际上，从 `fr_output()` 返回的信号：
```rust
let sig = make_port_signal(name, &port_path, SignalKind::Output, dim, dtype, ...);
builder.current_signals.insert(name.to_string(), sig.clone());
```

`make_port_signal` 创建的 PySignal 的 `expr` 是 `None`。所以 `plant.y` 的 `expr` 应该是 `None`。

但 `__getitem__` 返回的是 `PySignal` 的 clone。如果原始信号有 `expr`，clone 也会有。

让我重新检查...

实际上，从当前代码看，`PyBlockHandle` 的 `signals` 是在 `end_block` 时复制 `current_signals` 的：
```rust
let sigs = std::mem::take(&mut self.current_signals);
let handle = PyBlockHandle::with_signals(path.clone(), sigs);
```

而 `current_signals` 中存储的信号是由各个声明函数（fr_input, fr_state, fr_output 等）创建的。这些信号通过 `make_port_signal` 创建：

```rust
fn make_port_signal(name, path, kind, dim, dtype, unit, description, expr, expr_id, manifold, default_value) -> PySignal {
    PySignal::from_parts(name, path, kind, dim, dtype, unit, description, expr, expr_id, manifold, default_value)
}
```

fr_output 创建的信号：
```rust
let sig = make_port_signal(name, &port_path, SignalKind::Output, dim, dtype, unit, description, None, None, None, None);
```

expr 为 None！所以 `plant.y` 的 `expr` 应该是 None。

那为什么 `is_simple_identity_ref` 要处理 `expr: Some(inner)` 的情况？

可能是因为某些信号（如通过 `expr()` 创建的，或经过算术运算后的）会被存入 `current_signals`。比如：

```python
@fr.block
def MyBlock():
    x = fr.state("x", (3,))
    y = x + 1  # y 是一个 expr 信号
    # 如果 y 被存入 current_signals...
```

但当前代码中，只有声明函数（input, state, output 等）会把信号存入 `current_signals`。`x + 1` 的结果不会被自动存入。

所以情况 B（`expr: Some(inner)`）可能是为了处理未来可能的扩展，或者处理某些特殊场景。

无论如何，`is_simple_identity_ref` 的命名和实现都不清晰。

### 7.4 正确的判断逻辑

如果我们要判断"这个表达式是否等价于一个直接物理信号引用"，正确的逻辑应该是：

```rust
fn is_direct_signal_ref(node: &ExprNode) -> bool {
    match node {
        // 直接物理信号引用
        ExprNode::Signal { path, signal_kind, expr: None, .. } => {
            !path.is_empty() && signal_kind.is_physical()
        }
        // 不支持其他情况
        _ => false,
    }
}
```

不需要递归检查 `expr: Some(inner)`，不需要处理 `identity` op。

但这样会有一个问题：如果 `plant.y` 的 `expr` 确实不为 None（比如因为某些原因），这个简化版会返回 false，导致总是创建 auto_expr_block。

这会导致冗余的 Expr Block 创建，但不会导致错误结果（只是性能开销）。

---

## 8. 常量处理的维度推断问题

### 8.1 当前行为

```python
def _as_signal(value):
    if isinstance(value, PySignal):
        return value
    return expr("const", value)  # shape=None → dim=Scalar()
```

### 8.2 问题场景

```python
# 场景 1：常量输出
fr.output("y", [1.0, 2.0, 3.0], dim=(3,))  # ✅ 用户显式传入 dim

# 场景 2：常量系统输出
fr.export(y=[1.0, 2.0, 3.0])  # ❌ sig.dim=Scalar()，错误的维度信息

# 场景 3：dynamics 中的常量
fr.dynamics({x: [1.0, 2.0, 3.0]})  # ❌ 常量维度为 Scalar()
```

### 8.3 问题根因

`expr("const", value)` 在 Rust 侧：
```rust
make_expr_signal("const", args, kwargs, shape=None, dtype=None)
// → PySignal { dim=Scalar(), dtype=Float, ... }
```

`py_to_json_value()` 会递归转换 Python 值为 JSON，但 `make_expr_signal` 不使用这个 JSON 的 shape 来推断维度。

### 8.4 可能的修复

方案 A：在 `expr("const", value)` 中推断 shape
```rust
fn expr_py(op, args, kwargs) {
    if op == "const" {
        let value = py_to_json_value(py, &args[0])?;
        let shape = infer_json_shape(&value);  // 从 JSON 推断
        let dtype = infer_json_dtype(&value);
        make_expr_signal(op, vec![json_to_expr_node(value)], kwargs, Some(shape), Some(dtype))
    }
}
```

方案 B：在 Python 侧推断
```python
def _as_signal(value):
    if isinstance(value, PySignal):
        return value
    if hasattr(value, "shape"):  # numpy array
        return expr("const", value, shape=value.shape)
    if isinstance(value, list):
        shape = infer_list_shape(value)  # 递归推断嵌套 list 的 shape
        return expr("const", value, shape=shape)
    return expr("const", value)
```

---

## 9. 发现的设计矛盾汇总

### 矛盾 1：output vs outputs 的参数模式不一致

| 维度 | `fr.output()` | `fr.export()` |
|------|--------------|----------------|
| dim | 必填参数 | 从 sig 自动推断 |
| dtype | 默认 "Float" | 从 sig 自动推断 |
| 值类型 | Any（自动 _as_signal） | Any（自动 _as_signal） |

**影响**：用户困惑。为什么 Block 输出必须显式声明 dim，而 System 输出自动推断？

**建议**：统一为"可从信号推断，用户可覆盖"。即 `output(name, value, dim=None, dtype=None, ...)`，当 dim/dtype 为 None 时从 value 推断。

### 矛盾 2：connect 和 system_output 对简单引用的处理不一致

| 场景 | 简单引用处理 | 复杂表达式处理 |
|------|------------|--------------|
| `fr.connect(src, dst)` | 直接 connection | auto_expr_block |
| `fr.export(y=src)` | 直接 connection | auto_expr_block |

看起来两者都区分简单引用和复杂表达式。但：
- `connect` 用 `src_path.is_empty()` 判断
- `system_output` 用 `is_simple_identity_ref()` 判断

这两个判断标准是否等价？

- `src_path.is_empty()`：只检查 PySignal 的 path 是否为空。物理信号 path 非空，表达式 path 为空。
- `is_simple_identity_ref()`：递归检查 ExprNode 结构。

对于物理信号，两者都返回"简单"。对于表达式，两者都返回"复杂"。所以在这个层面上它们是等价的。

但 `is_simple_identity_ref` 额外处理了 `identity` op 和嵌套 `expr`，这些是 `connect` 不处理的。这造成了不一致。

### 矛盾 3：identity op 的双重身份

- 作为 OpRegistry 中的真实 builtin op
- 作为引用检查中被解包的"透明包装"

这是旧架构到新架构的过渡残留。identity 已经没有存在的必要。

### 矛盾 4：SignalKind::is_physical() 排除 SystemOutput

```rust
fn is_physical(&self) -> bool {
    !matches!(self, SignalKind::Expr | SignalKind::Const | SignalKind::SystemOutput)
}
```

SystemOutput 是物理端口（有路径、有维度），但被排除。这可能导致嵌套系统中的问题：如果 subsystem 的 system_output 被另一个 subsystem 引用，它的 kind 是 SystemOutput，is_physical() 返回 false，is_simple_identity_ref 返回 false，导致不必要的 auto_expr_block 创建。

### 矛盾 5：override_expr_meta 在 fr_system_output 中是冗余的

`fr_system_output` 中：
```rust
let expr_node = signal.to_expr_node();
let expr_node = override_expr_meta(expr_node, dim, dtype);
```

dim 和 dtype 来自 `sig.dim` 和 `sig.dtype`。`to_expr_node()` 已经包含了这些值。覆盖前后值相同。

### 矛盾 6：fr_output 返回的 PySignal 不包含覆盖后的元数据

```rust
fn fr_output(...) {
    let expr_node = signal.to_expr_node();
    let expr_node = override_expr_meta(expr_node, dim, dtype);  // 覆盖 expr_node
    // ... 写入 blk.output_exprs["name"] = expr_node

    let sig = make_port_signal(name, &port_path, SignalKind::Output, dim, dtype, ...);
    builder.current_signals.insert(name.to_string(), sig.clone());
    Ok(sig)
}
```

返回的 `sig` 的 dim/dtype 是用户传入的，这是正确的。但 `expr_node` 的覆盖只是为了存入 `output_exprs`。

问题：如果用户后续用 `fr.output("z", y, ...)` 引用 `y`，`y` 的 `expr` 是 None，所以不会用到覆盖后的 expr_node。但如果用户做了 `y + 1`，会触发 `y.to_expr_node()`，返回的 ExprNode 的 dim/dtype 是原始值（未覆盖的）。

等等，不对。`y` 的 PySignal 的 `dim` 和 `dtype` 已经被覆盖为传入值了（通过 `make_port_signal`）。`to_expr_node()` 返回的 ExprNode 的 dim/dtype 来自 PySignal 的字段，所以是正确的。

所以这不是问题。

---

## 10. 推荐的 API 规范

### 10.1 原则

1. **统一表达式处理**：无论 connect、output、outputs 还是 dynamics，表达式处理逻辑一致
2. **消除 identity op**：完全移除，功能由 `override_expr_meta` 取代
3. **统一 dim/dtype 推断**：所有声明函数支持"自动推断 + 用户覆盖"模式
4. **简化引用判断**：不需要递归检查，简单判断 path 是否非空即可

### 10.2 推荐的 API 行为

#### output() — Block 输出

```python
def output(name, value, *, dim=None, dtype=None, unit="", description=""):
    """
    声明 Block 输出端口。

    Parameters
    ----------
    name : str
        输出端口名
    value : PySignal | Any
        输出值。可以是物理信号引用、表达式或 Python 常量。
        常量会自动包装为 `expr("const", value)`。
    dim : Dimension, optional
        输出维度。如果不指定，从 value 推断：
        - PySignal → 使用 signal.dim
        - list → 根据嵌套深度推断
        - numpy array → 使用 .shape
        - 标量 → Scalar()
    dtype : DType, optional
        数据类型。如果不指定，从 value 推断。
    """
```

行为：
1. `sig = _as_signal(value)` — 非 PySignal → 包装为 const
2. `dim = dim or infer_dim(value)` — 推断维度
3. `dtype = dtype or infer_dtype(value)` — 推断数据类型
4. Rust 侧：`override_expr_meta(expr_node, dim, dtype)` — 覆盖元数据
5. 写入 `blk.outputs` 和 `blk.output_exprs`

#### outputs() — System 输出

```python
def outputs(**items):
    """
    声明 System 根输出端口。

    每个 value 可以是物理信号引用、表达式或 Python 常量。
    如果 value 是复杂表达式，自动创建匿名 Expr Block。
    如果 value 是直接物理信号引用，建立直接 connection。
    """
```

行为：
1. 对每个 `name, value`：
2. `sig = _as_signal(value)`
3. `dim = infer_dim(value)` — 从 value 推断
4. `dtype = infer_dtype(value)`
5. Rust 侧 `_fr_system_output(name, sig, dim, dtype, ...)`：
   - 如果 `sig.path` 非空（物理信号）→ 直接建立 connection
   - 如果 `sig.path` 为空（表达式）→ 创建 auto_expr_block
   - 不需要 `is_simple_identity_ref`，不需要递归检查

#### connect() — 连接

```python
def connect(src, dst):
    """
    连接源端口/表达式到目标输入端口。

    如果 src 是表达式，自动创建匿名 Expr Block。
    """
```

行为：
1. 如果 `src.path` 非空 → 直接 connection
2. 如果 `src.path` 为空 → auto_expr_block + connection
3. 与 system_output 的处理逻辑一致

### 10.3 推荐的实现变更

#### 变更 1：删除 identity op

- 从 `OpRegistry` 删除 `identity` 条目
- 从运行时求值器删除 `if op == "identity"` 处理
- 从 `is_simple_identity_ref` 删除 identity 分支（或直接删除整个函数）

#### 变更 2：重命名并简化引用检查

```rust
/// 判断 ExprNode 是否等价于一个直接的物理信号引用。
/// 如果是，可以直接建立 connection，不需要创建 auto_expr_block。
fn is_direct_signal_ref(node: &ExprNode) -> bool {
    matches!(node, ExprNode::Signal { path, signal_kind, expr: None, .. }
        if !path.is_empty() && signal_kind.is_physical())
}
```

#### 变更 3：修复 SignalKind::is_physical()

```rust
fn is_physical(&self) -> bool {
    !matches!(self, SignalKind::Expr | SignalKind::Const)
    // SystemOutput 是物理端口，应包含在内
}
```

#### 变更 4：统一 dim/dtype 推断

在 Python 侧添加推断逻辑：
```python
def infer_dim(value):
    if isinstance(value, PySignal):
        return value.dim
    if hasattr(value, "shape"):
        return tuple(value.shape)
    if isinstance(value, list):
        return _infer_list_shape(value)
    return ()  # scalar


def infer_dtype(value):
    if isinstance(value, PySignal):
        return value.dtype
    if isinstance(value, bool):
        return "Bool"
    if isinstance(value, (int, float)):
        return "Float"
    # list → 检查第一个元素
    return "Float"
```

#### 变更 5：统一 output 和 outputs 的参数模式

`output(name, value, dim=None, dtype=None, ...)`
`outputs(**items)` — items 的 dim/dtype 从 value 推断

两者都支持自动推断 + 用户覆盖。

#### 变更 6：删除 fr_system_output 中冗余的 override_expr_meta

`fr_system_output` 中，由于 dim/dtype 来自 `sig.to_expr_node()` 已有的值，不需要覆盖。直接移除 `override_expr_meta` 调用。

---

## 11. TDD 测试发现的运行时 Bug（Phase K → L / 2026-06-05 ~ 2026-06-06）

`python/tests/test_api_compliance.py`（69 测试，9 大类）对照 IDEAL_API_DESIGN.md 进行 TDD 评估时发现 3 个运行时 bug，已于 Phase L 全部修复。

### Bug 1: `fr.math.norm()` 运行时失败 — ✅ Fixed (Phase L / 2026-06-05)

**现象**: `fr.constrain({q: q / fr.math.norm(q)})` 在 `lower_expr_node` 中，对 `truediv` 求值时 `args[1]` 为 None。

**根因**: MathBackend 协议通过 `getattr(backend, "norm")` 动态分发 op。测试后端 `_NumpyMiniBackend` 缺少 `norm`、`dot`、`sqrt` 等方法。OpRegistry 正确，evaluator 分发正确 — 仅测试后端不完整。

**修复**: `_NumpyMiniBackend` 补充了全部 ~55 个 MathBackend 协议方法

**涉及**: `python/tests/test_api_compliance.py`（`_NumpyMiniBackend` 类）

### Bug 2: Auto_expr_block 输出未进入 `signal_bus` — ✅ Fixed (Phase L / 2026-06-06)

**现象**: `(u + 1.0) >> dst.v` 或 `fr.export(scaled=b.y * 2.0)` 在编译时正确创建 synthetic Expr Block，但运行时 Phase 2 的 `signal_bus["Root._expr_connect_1::out"]` 抛出 KeyError。

**根因**: `src/compiler/lower.rs:substitute_signal_refs()` 的 else 分支在 wrapper Signal (path="", signal_kind=Expr) 未匹配时只做 `node.clone()`，未递归进入内部表达式树。信号路径（如 `Root::u`）未被替换为 block-local 路径（如 `Root._expr_connect_1::in0`），导致 `output_source()` 找不到匹配的 input 路径，输出被错误分类为 `state`。Phase 1 在无 input 信号下求值失败（KeyError 被静默吞掉），Phase 2 又只处理 `input` 分类的输出 → 输出永远丢失。

**修复**: else 分支改为显式构造 `ExprNode::Signal { ..., expr: recursively_substituted }`，即使 wrapper path 不匹配也递归处理 inner expr

**涉及**: `src/compiler/lower.rs`

### Bug 3: Subsystem 编译链断裂 — ✅ Fixed (Phase L / 2026-06-05 ~ 2026-06-06)

**现象**: `@fr.system` 嵌套在其他 system 内时，`inner.x` 在 DSL 层即抛 SignalNotFound。

**根因（四层）**:
1. **Python DSL 层** — `end_subsystem()` 只将 `system_outputs` 注册到 `PySubsystemHandle.ports`，未注册 `system_inputs`（`src/ffi/builder.rs:307-329`）
2. **Materialize 层** — `materialize_system()` 将 full-path key（如 `"Root.inner.Block1"`）当作 local name 再次拼接，产生双重路径（`src/compiler/materialize.rs:198-210`）
3. **System IR 层** — `collect_blocks()` 非 root 路径时同样的路径加倍 bug（`src/ir/system.rs:61-78`）
4. **Expr block 路由** — 与 Bug 2 相同根因：`substitute_signal_refs()` 递归缺失导致 subsystem 内 Expr block 输出被错误分类

**修复**: Phase 2B 修复了 DSL/构建/验证层的 7 处问题；Phase 2C 修复了与 Bug 2 共同的 `substitute_signal_refs()` 递归缺失

**涉及**: `src/ffi/builder.rs`、`src/compiler/materialize.rs`、`src/ir/system.rs`、`src/compiler/check.rs`、`src/compiler/lower.rs`

---

## 附录：相关代码位置速查

| 符号 | 文件 | 行号 |
|------|------|------|
| `override_expr_meta` | `src/ffi/builder.rs` | 1029 |
| `is_simple_identity_ref` | `src/ffi/builder.rs` | 1071 |
| `fr_output` | `src/ffi/builder.rs` | 692 |
| `fr_system_output` | `src/ffi/builder.rs` | 849 |
| `fr_connect` | `src/ffi/builder.rs` | 793 |
| `identity` (OpRegistry) | `src/ir/ops.rs` | 55 |
| `expr_py` | `src/ffi/authoring.rs` | 740 |
| `make_expr_signal` | `src/ffi/authoring.rs` | 178 |
| `PySignal` | `src/ffi/authoring.rs` | 216 |
| `_as_signal` | `python/fly_ruler_core/core/api/declarations.py` | 49 |
| `output()` (Python) | `python/fly_ruler_core/core/api/declarations.py` | 142 |
| `outputs()` (Python) | `python/fly_ruler_core/core/api/declarations.py` | 233 |
| `lower_expr_node` | `python/fly_ruler_core/core/runtime/evaluator.py` | 49 |
| `auto_expr_block` | `src/compiler/lower.rs` | 170 |
| `SignalKind::is_physical` | `src/ir/kind.rs` | 37 |
