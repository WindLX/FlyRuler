# FlyRuler 建模层 API 设计文档

> 版本：v2.0  
> 范围：建模期公共 API（`@fr.block` / `@fr.system` / 声明函数）  
> 核心追求：**声明即结构，推导即类型，连接即数据流**

---

## 目录

1. [设计哲学](#1-设计哲学)
2. [核心抽象](#2-核心抽象)
3. [API 总览](#3-api-总览)
4. [Block 端口声明](#4-block-端口声明)
5. [Block 语义声明](#5-block-语义声明)
6. [System 组装](#6-system-组装)
7. [连接](#7-连接)
8. [表达式语义](#8-表达式语义)
9. [常量与维度推断](#9-常量与维度推断)
10. [Resource 声明](#10-resource-声明)
11. [子系统](#11-子系统)
12. [完整示例](#12-完整示例)
13. [与现有 API 的差异](#13-与现有-api-的差异)

---

## 1. 设计哲学

### 1.1 声明即结构

写代码就是在画拓扑图。每一个声明函数都在描述系统的某个方面：
- `fr.state("x", 3)` → "这里有一个 3 维状态"
- `fr.output("y", x + u)` → "y 等于 x 加 u"
- `plant.y >> controller.u` → "plant 的输出连到 controller 的输入"

代码的字面结构就是系统的结构。没有隐式行为，没有魔法转换。

### 1.2 推导即类型

元数据（dim, dtype）优先从上下文推导，用户只在需要覆盖时显式声明：

```python
fr.param("m", default=1000.0)        # dim=(), dtype=Float，从 default 推导
fr.output("y", plant.y)              # dim/dtype 继承 plant.y
fr.output("z", plant.y + offset)     # dim/dtype 从表达式推导，用户可覆盖
```

### 1.3 连接即数据流

`>>` 不只是语法糖，它是数据流的有向边。连接声明了信号从哪来、到哪去。

System 内的一切都是连接：block 之间的连接、系统输入到 block 的连接、block 输出到系统边界的连接。

### 1.4 无 return 的 System

System 是一个作用域，不是函数。`fr.export()` 是一个声明动作，不是返回值。

```python
@fr.system
def ClosedLoop():
    ref = fr.input("ref", 3)
    plant = Plant(name="plant")
    
    ref >> plant.u
    fr.export(y=plant.y)      # 声明系统输出，不 return
```

如果用户不写 `fr.export()`，系统没有输出端口（空边界）。这是合法的。

---

## 2. 核心抽象

### 2.1 Signal

建模中的唯一值类型。两种内部形态，用户不可见差异：

**端口引用（PortRef）**
- 有稳定路径，如 `"Root.plant::y"`
- 对应声明的端口
- 不携带计算逻辑

**表达式（Expression）**
- 无路径
- 内部是表达式树（op + args）
- 在 System 上下文中自动物化为 Expr Block

Signal 支持的操作：
```python
# 算术
a + b, a - b, a * b, a / b, a // b, a % b, a ** b, a @ b
-a, +a, abs(a), a.T

# 索引
a[0], a[1:3], a[:, 0]

# 连接
src >> dst

# 数学函数
fr.math.sin(a), fr.math.norm(a), fr.math.dot(a, b)
```

### 2.2 BlockDefinition / SystemDefinition

```python
@fr.block
def PID(kp: float = 1.0):
    ...

@fr.system
def ControlLoop():
    ...
```

两者都是可调用对象。调用时：
- BlockDefinition → 在当前 System 作用域内实例化 Block
- SystemDefinition → 如果无父作用域，创建顶级系统；如果在 System 内，创建子系统

---

## 3. API 总览

### 3.1 声明函数

| 函数 | 作用域 | 参数 | 返回值 | 功能 |
|------|--------|------|--------|------|
| `fr.input(name, dim, ...)` | Block / System | name, dim | Signal | 声明输入端口 |
| `fr.state(name, dim, ...)` | Block | name, dim | Signal | 声明连续状态 |
| `fr.dstate(name, dim, ...)` | Block | name, dim | Signal | 声明离散状态 |
| `fr.param(name, ...)` | Block | name, default, dim | Signal | 声明参数 |
| `fr.output(name, value, ...)` | Block | name, value | Signal | 声明 Block 输出 |
| `fr.dynamics(mapping)` | Block | {Signal: value} | None | 声明连续动力学 |
| `fr.next_step(mapping)` | Block | {Signal: value} | None | 声明离散更新 |
| `fr.constrain(mapping)` | Block | {Signal: value} | None | 声明状态约束 |
| `fr.effects(**items)` | System / Block | name=value | None | 声明 effects |
| `fr.export(**items)` | System | name=value | None | 声明系统输出 |
| `fr.connect(src, dst)` | System | Signal, Signal | None | 连接端口 |

### 3.2 公共类型

```python
Dimension = tuple[int, ...] | int | None
DType = "Float" | "Bool"
ManifoldType = "Euclidean" | "SO3"
```

---

## 4. Block 端口声明

### 4.1 `fr.input(name, dim, *, dtype="Float", unit="", description="")`

```python
@fr.block
def Plant():
    u = fr.input("u", 3)                      # 3 维向量
    cmd = fr.input("cmd", 4, dtype="Bool")    # 4 维布尔
```

**参数**：
- `name` —— 端口名，Block 内唯一
- `dim` —— 维度。`int` → 向量；`tuple` → 张量
- `dtype` —— 默认 `"Float"`
- `unit`, `description` —— 仅文档

**返回值**：Signal，`kind="input"`

**作用域**：Block 或 System 内。System 内声明系统根输入。

### 4.2 `fr.state(name, dim, *, manifold="Euclidean", dtype="Float", unit="", description="")`

```python
@fr.block
def Attitude():
    q = fr.state("q", (4,), manifold="SO3")              # scalar-first quaternion
    R = fr.state("R", (3, 3), manifold="SO3")             # row-major rotation matrix
    omega = fr.state("omega", 3)              # 角速度
```

**参数**：
- `manifold` —— `"Euclidean"`（默认）或 `"SO3"`
- 其余同 `fr.input`

**返回值**：Signal，`kind="state"`

**作用域**：仅 Block 内。

### 4.3 `fr.dstate(name, dim, *, dtype="Float", unit="", description="")`

```python
@fr.block
def Counter():
    count = fr.dstate("count", 1)
```

**返回值**：Signal，`kind="dstate"`

**作用域**：仅 Block 内。

### 4.4 `fr.param(name, *, default=None, dim=None, dtype="Float", unit="", description="")`

```python
@fr.block
def Gain():
    k = fr.param("k", default=1.0)            # 标量，从 default 推导
    b = fr.param("b", dim=3, default=0.0)     # 3 维，显式覆盖
    m = fr.param("m", default=[1.0, 2.0, 3.0]) # 3 维，从 list 推导
```

**参数**：
- `default` —— 默认值。如果提供，`dim` 可从其推断
- `dim` —— 维度。如果未提供，必须从 `default` 推断；否则 `TypeError`

**推断规则**：
| default 类型 | 推断 dim |
|-------------|---------|
| `int` / `float` / `bool` | `()` |
| `list[float]` | `(len(list),)` |
| `list[list[float]]` | `(rows, cols)` |
| `numpy.ndarray` | `tuple(arr.shape)` |
| `Signal` | `signal.dim` |

**返回值**：Signal，`kind="param"`

**作用域**：仅 Block 内。

### 4.5 `fr.output(name, value, *, dim=None, dtype=None, unit="", description="")`

**Block 内唯一的输出声明方式。**

```python
@fr.block
def Plant():
    x = fr.state("x", 3)
    u = fr.input("u", 3)
    
    fr.output("y", x)                # 透传，继承 x 的元数据
    fr.output("z", x + u)            # 表达式，从表达式推导 dim
    fr.output("w", x + u, dim=3)     # 表达式，用户覆盖 dim
    fr.output("bias", 0.5)           # 常量，dim=()
```

**参数**：
- `name` —— 输出端口名
- `value` —— 输出值。Signal 或任意 Python 值（自动包装为常量）
- `dim` —— 维度，默认从 `value` 推断
- `dtype` —— 数据类型，默认从 `value` 推断

**推断规则**：
- Signal → `signal.dim` / `signal.dtype`
- 标量 → `()` / `"Float"`
- list → 递归推断嵌套维度
- ndarray → `arr.shape` / 根据 `arr.dtype` 推断

**覆盖规则**：`dim`/`dtype` 显式传入 → 覆盖推断值

**返回值**：Signal，`kind="output"`

**作用域**：仅 Block 内。

---

## 5. Block 语义声明

### 5.1 `fr.dynamics(mapping)`

```python
@fr.block
def SpringMass():
    x = fr.state("x", 1)
    v = fr.state("v", 1)
    u = fr.input("u", 1)
    k = fr.param("k", default=1.0)
    
    fr.dynamics({
        x: v,
        v: -k * x + u,
    })
```

**参数**：
- `mapping` —— `dict[Signal, Any]`。键必须是 `fr.state()` 返回的 Signal

**约束**（编译期检查）：
- 键必须是当前 Block 的 `state` Signal
- 每个 state 只能出现一次
- 值的维度必须与对应 state 的维度匹配

**返回值**：`None`

**作用域**：仅 Block 内。

### 5.2 `fr.next_step(mapping)`

```python
@fr.block
def DiscreteController():
    x_d = fr.dstate("x_d", 2)
    u = fr.input("u", 2)
    
    fr.next_step({
        x_d: 0.9 * x_d + 0.1 * u,
    })
```

参数、约束同 `fr.dynamics`，但键必须是 `fr.dstate()` 返回的 Signal。

### 5.3 `fr.constrain(mapping)`

约束在积分步后施加。

```python
@fr.block
def Attitude():
    q = fr.state("q", 4, manifold="SO3")
    fr.constrain({q: q / fr.math.norm(q)})
```

### 5.4 `fr.effects(**items)`

每步求值但不影响状态的表达式。Block effect 使用 `<block>::<name>` 路径；System effect 使用 `<system>::<name>` 路径。System 本身不执行表达式，因此编译器会在声明作用域内创建 synthetic `Effect` Block，并让它参与普通依赖路由、execution slice 和 effect vector 布局。

```python
@fr.block
def Aircraft():
    v = fr.state("v", 3)
    m = fr.param("m", default=1000.0)
    fr.effects(ke=0.5 * m * fr.math.dot(v, v))
```

System 可以直接聚合多个 Block 或 subsystem 的信号，无需为 telemetry 手写包装 Block：

```python
@fr.system
def AircraftSystem():
    body = RigidBody(name="body")
    aero = Aerodynamics(name="aero")
    fr.effects(load_power=fr.math.dot(aero.force, body.velocity))
```

---

## 6. System 组装

### 6.1 `fr.input(name, dim, *, dtype="Float", unit="", description="")`

在 System 作用域中声明**系统根输入端口**。

```python
@fr.system
def ControlLoop():
    ref = fr.input("ref", 3)
    meas = fr.input("meas", 3)
```

**返回值**：Signal，`kind="system_input"`

### 6.2 `fr.export(**items)`

**System 内唯一的输出声明方式。** 声明系统输出端口。

```python
@fr.system
def ControlLoop():
    ref = fr.input("ref", 3)
    plant = Plant(name="plant")
    
    ref >> plant.u
    fr.export(y=plant.y)
    fr.export(err=ref - plant.y)
```

**参数**：
- `**items` —— `name=value` 对。值可以是 Signal 或 Python 常量

**行为**：
- 值是直接物理信号引用 → 建立 connection
- 值是表达式 → 创建 auto_expr_block，建立 connection
- dim/dtype 从 value 推断，不允许显式传入

**返回值**：`None`

**作用域**：仅 System 内。

**注意**：不需要 return。`fr.export()` 是声明动作，直接写入 builder。

---

## 7. 连接

### 7.1 `fr.connect(src, dst)`

```python
fr.connect(plant.y, controller.u)
```

**参数**：
- `src` —— 源 Signal（端口引用或表达式）
- `dst` —— 目标 Signal（必须是 Block 的 input 端口）

**行为**：
- `src` 是物理信号 → 直接 connection
- `src` 是表达式 → 创建 auto_expr_block + connection

**返回值**：`None`

### 7.2 `src >> dst`

语法糖，等价于 `fr.connect(src, dst)`。

```python
ref >> controller.setpoint
controller.command >> plant.u
```

**链式语义**：`a >> b >> c` → `connect(a, b)` 然后 `connect(b, c)`

---

## 8. 表达式语义

### 8.1 Signal 运算

```python
# 二元运算
a + b, a - b, a * b, a / b, a // b, a % b, a ** b, a @ b

# 反向运算
2.0 + a    # Python 自动调用 a.__radd__(2.0)

# 一元运算
-a, +a, abs(a), a.T

# 索引
a[0], a[1:3], a[:, 0]

# 数学函数
fr.math.sin(a), fr.math.cos(a), fr.math.exp(a)
fr.math.norm(a), fr.math.dot(a, b), fr.math.stack([a, b])
```

### 8.2 表达式在不同上下文的行为

**Block 内**：表达式直接存入 `output_exprs` / `dynamics` 等，运行时 eval。

**System 内**：表达式必须物化为 Block（auto_expr_block）。

```python
@fr.system
def MySystem():
    u = fr.input("u", 3)
    plant = Plant(name="plant")
    
    (u + [1.0, 2.0, 3.0]) >> plant.u    # 自动创建 Expr Block
    fr.export(y=plant.y * 2.0)           # 自动创建 Expr Block
```

---

## 9. 常量与维度推断

### 9.1 自动包装

非 Signal 值在需要时自动包装为 `expr("const", value)`：

```python
fr.output("y", 1.0)           # 1.0 → const
fr.dynamics({x: 0.0})         # 0.0 → const
fr.export(y=[1, 2, 3])        # [1, 2, 3] → const
x + 1.0                       # 1.0 → const
x * [1, 2]                    # [1, 2] → const
```

### 9.2 推断规则

| Python 值 | 推断 Dimension | 推断 DType |
|-----------|---------------|-----------|
| `int` / `float` | `()` | `"Float"` |
| `bool` | `()` | `"Bool"` |
| `list[float]` | `(len(list),)` | `"Float"` |
| `list[list[float]]` | `(rows, cols)` | `"Float"` |
| `numpy.ndarray` | `tuple(arr.shape)` | 根据 `arr.dtype` |
| `Signal` | `signal.dim` | `signal.dtype` |

---

## 10. Resource 声明

Resource 是大数据量对象（插值表、查找表等）。**Rust 侧不持有 resource 数据**，只记录声明信息。

### 10.1 `fr.resource.interpolator(name, grid_points, values, *, method="linear", n_out=None)`

```python
@fr.block
def AeroLookup():
    alpha = fr.input("alpha", 1)
    
    cl_table = fr.resource.interpolator(
        name="cl",
        grid_points=[np.linspace(-10, 30, 41)],  # 大数组，留在 Python 侧
        values=cl_data,                            # 大数组，留在 Python 侧
        method="linear",
    )
    
    cl = cl_table(alpha)
    fr.output("cl", cl)
```

**参数**：
- `name` —— resource 名，Block 内唯一
- `grid_points` —— 网格点列表（numpy array，留在 Python 侧）
- `values` —— 插值值（numpy array，留在 Python 侧）
- `method` —— 插值方法
- `n_out` —— 输出维度

**行为**：
1. Python 侧记录 resource 声明（名称、类型、引用）
2. Rust 侧只收到 `{name, kind, shape, dtype}`，**不收到数据内容**
3. 编译产物中 resource 以**路径引用**形式存在
4. 运行时/CodeGen 通过路径查找实际的 resource 数据

**返回值**：Resource 对象（可调用，调用时生成 `resource_call` 表达式节点）

### 10.2 Resource 的数据流

```
建模期：
  Python 用户代码 → fr.resource.interpolator(name="cl", grid_points=arr, values=arr)
    │
    ├──→ Python 侧：保存 resource 数据到 `_RESOURCE_REGISTRY[path]`
    │              {grid_points, values, method, n_out}
    └──→ Rust 侧：只收到 {name: "cl", kind: "interpolator"}
                   // 不含数据内容

编译产物：
  ExprNode::Resource { path: "Root.AeroLookup::cl", name: "cl", resource_kind: "interpolator" }
  // 注意：没有 data 字段！

运行时：
  Compiler.compile() 收集 builder.resource_paths，
  从 `_RESOURCE_REGISTRY` 提取数据注入 EvalContext.resource_data。
  evaluator.py 的 resource_call 从 context.resource_data[resource_path] 读取数据。
```

### 10.3 为什么 Rust 不应该持有 resource 数据

1. **大数组序列化开销**：grid_points + values 可能是 MB 级数据，Python ↔ Rust JSON 序列化性能极差
2. **Rust 不需要数据内容**：Rust 编译器只需要知道 resource 的 shape/dtype 来做 layout 分析，不需要实际数据值
3. **运行时灵活性**：resource 数据在运行时可以替换（热更新），不需要重新编译
4. **代码生成友好**：CodeGen 生成的代码中，resource 作为外部引用，通过路径加载

---

## 11. 子系统

### 11.1 语义

子系统 = 可复用的 System。语法上是 System，用法上像 Block。

```python
@fr.system
def InnerController():
    err = fr.input("err", 3)
    fr.export(cmd=2.0 * err)

@fr.system
def OuterSystem():
    ref = fr.input("ref", 3)
    inner = InnerController(name="inner")
    
    ref >> inner.err
    fr.export(cmd=inner.cmd)
```

### 11.2 行为规则

1. 同一个 `@fr.system` 可作为顶级系统或子系统
2. 在 System 体内调用 → `begin_subsystem` / `end_subsystem`，返回 `BlockHandle`-like
3. 子系统的 `export` 端口变为父系统的可见端口
4. 编译时 flatten 为 proxy port + connection + block

---

## 12. 完整示例

### 弹簧质量系统

```python
import fly_ruler as fr
import numpy as np


@fr.block
def SpringMass(m: float = 1.0, k: float = 1.0, c: float = 0.1):
    x = fr.state("x", 1)
    v = fr.state("v", 1)
    f = fr.input("f", 1)
    
    m_p = fr.param("m", default=m)
    k_p = fr.param("k", default=k)
    c_p = fr.param("c", default=c)
    
    fr.dynamics({
        x: v,
        v: (f - c_p * v - k_p * x) / m_p,
    })
    
    fr.output("x", x)
    fr.output("v", v)
    fr.output("energy", 0.5 * m_p * v ** 2 + 0.5 * k_p * x ** 2)


@fr.system
def ClosedLoop():
    ref = fr.input("ref", 1)
    plant = SpringMass(name="plant", m=2.0, k=10.0)
    
    ref >> plant.f
    fr.export(x=plant.x, v=plant.v, energy=plant.energy)


# 编译
builder = ClosedLoop()
model = fr.Compiler(backend="numpy").compile(builder)
```

### 带插值表的系统

```python
@fr.block
def AeroForce():
    alpha = fr.input("alpha", 1)
    
    cl_table = fr.resource.interpolator(
        name="cl",
        grid_points=[np.linspace(-10, 30, 41)],
        values=cl_data,
    )
    
    fr.output("cl", cl_table(alpha))


@fr.system
def Aircraft():
    alpha = fr.input("alpha", 1)
    aero = AeroForce(name="aero")
    
    alpha >> aero.alpha
    fr.export(cl=aero.cl)
```

---

## 13. 与现有 API 的差异

| 现有 API | 理想 API | 变化 |
|---------|---------|------|
| `return fr.outputs(y=val)` | `fr.export(y=val)` | 不 return，直接声明 |
| `fr.output(name, val, dim=3)` | `fr.output(name, val, dim=None)` | dim 变为可选，自动推断 |
| `fr.param(name, dim, default=...)` | `fr.param(name, default=...)` | dim 从 default 推断 |
| `identity` op | 删除 | 无意义，已被 override_expr_meta 取代 |
| `is_simple_identity_ref` | 删除 | 用 `path.is_empty()` 判断 |
| Resource 数据传入 Rust | Rust 只收元数据 | 避免大数组序列化 |
| `fr.outputs` 名称 | `fr.export` | 消除复数，明确语义 |
| `fr_system_output` 中 `override_expr_meta` | 删除 | 冗余调用 |
| `SignalKind::is_physical()` 排除 SystemOutput | 包含 SystemOutput | 修复 |
