# fly_ruler_core.api.types

> 本页由 `fr-docs-dev gen-api` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

声明句柄、信号和输入值的公开类型。

数值输入采用 NumPy ArrayLike 转换契约，运行时只接受实数和布尔标量、向量、矩阵。符号容器仅通过 math.vector / math.matrix 显式构造，不作为常量默认值。

## 公开成员

| 名称 | 类型 | 定义位置 |
| --- | --- | --- |
| [`Signal`](#signal) | 类 | 本页 |
| [`ModelDeclaration`](../model/declaration.md#modeldeclaration) | 类 | [fly_ruler_core.model.declaration](../model/declaration.md) |
| [`BlockHandle`](#blockhandle) | 类 | 本页 |
| [`SubsystemHandle`](#subsystemhandle) | 类 | 本页 |
| [`NumericValue`](#numericvalue) | 类型别名 | 本页 |
| [`ExpressionValue`](#expressionvalue) | 类型别名 | 本页 |
| [`ArrayValue`](#arrayvalue) | 类型别名 | 本页 |

## 定义

<a id="signal"></a>

### `Signal`

```python
class Signal
```

声明期的符号信号句柄，公开名称为 `fly_ruler_core.api.types.Signal`。

端口与数学表达式都用此类型表示；运算构造表达式，不立即求值。完整运算符、内建算子与形状示例见 [PySignal 与数学算子指南](/guide/components/core/09-signal-math)。

**运算符**

| 运算符 | 方法 | 说明 |
| --- | --- | --- |
| <code>repr()</code> | <code>&#95;&#95;repr&#95;&#95;</code> | 显示 Signal(完整路径) 或 Signal(<expr 算子名>)，用于声明期调试。 |
| <code>hash()</code> | <code>&#95;&#95;hash&#95;&#95;</code> | 按端口路径或表达式 ID 取哈希，使信号可作为 dynamics 等映射的键。 |
| <code>布尔求值</code> | <code>&#95;&#95;bool&#95;&#95;</code> | 信号不能用作布尔值；调用即抛 TypeError。 |
| <code>+</code> | <code>&#95;&#95;add&#95;&#95;</code> | <code>a + b</code>：逐元素加法；支持标量与向量或矩阵混算。 |
| <code>+（右操作数）</code> | <code>&#95;&#95;radd&#95;&#95;</code> | <code>常量 + a</code>：反向逐元素加法，常量在左、信号在右。 |
| <code>-</code> | <code>&#95;&#95;sub&#95;&#95;</code> | <code>a - b</code>：逐元素减法，保留左右操作数顺序。 |
| <code>-（右操作数）</code> | <code>&#95;&#95;rsub&#95;&#95;</code> | <code>常量 - a</code>：从左侧常量逐元素减去信号。 |
| <code>*</code> | <code>&#95;&#95;mul&#95;&#95;</code> | <code>a * b</code>：逐元素乘法，不是矩阵乘法；矩阵乘法用 <code>@</code>。 |
| <code>*（右操作数）</code> | <code>&#95;&#95;rmul&#95;&#95;</code> | <code>常量 * a</code>：反向逐元素乘法，可用标量缩放信号。 |
| <code>/</code> | <code>&#95;&#95;truediv&#95;&#95;</code> | <code>a / b</code>：逐元素真除法；不会自动保护零分母。 |
| <code>/（右操作数）</code> | <code>&#95;&#95;rtruediv&#95;&#95;</code> | <code>常量 / a</code>：逐元素用左侧常量除以信号。 |
| <code>@</code> | <code>&#95;&#95;matmul&#95;&#95;</code> | <code>a @ b</code>：矩阵乘法或向量内积，等价于 <code>fr.math.matmul(a, b)</code>。 |
| <code>@（右操作数）</code> | <code>&#95;&#95;rmatmul&#95;&#95;</code> | <code>常量 @ a</code>：常量在左、信号在右的矩阵乘法。 |
| <code>**</code> | <code>&#95;&#95;pow&#95;&#95;</code> | <code>a ** b</code>：逐元素幂；三参数 pow 的 modulo 当前被忽略。 |
| <code>**（右操作数）</code> | <code>&#95;&#95;rpow&#95;&#95;</code> | <code>常量 ** a</code>：逐元素以左侧常量为底、信号为指数；modulo 被忽略。 |
| <code>取负</code> | <code>&#95;&#95;neg&#95;&#95;</code> | <code>-a</code>：逐元素取负，返回新的表达式信号。 |
| <code>[]</code> | <code>&#95;&#95;getitem&#95;&#95;</code> | 静态索引支持整数/切片与矩阵元组；符号索引用 <code>fr.math.get_at</code>。 |
| <code>&gt;&gt;</code> | <code>&#95;&#95;rshift&#95;&#95;</code> | <code>a &gt;&gt; b</code> 等价于 <code>fr.connect(a, b)</code>，返回 b 以便链式书写。 |
| <code>&gt;</code> | <code>&#95;&#95;gt&#95;&#95;</code> | <code>a &gt; b</code>：逐元素大于比较，返回 Bool 信号而非 Python bool。 |
| <code>&lt;</code> | <code>&#95;&#95;lt&#95;&#95;</code> | <code>a &lt; b</code>：逐元素小于比较，返回 Bool 信号而非 Python bool。 |
| <code>&gt;=</code> | <code>&#95;&#95;ge&#95;&#95;</code> | <code>a &gt;= b</code>：逐元素大于等于比较，返回 Bool 信号而非 Python bool。 |
| <code>&lt;=</code> | <code>&#95;&#95;le&#95;&#95;</code> | <code>a &lt;= b</code>：逐元素小于等于比较，返回 Bool 信号而非 Python bool。 |

<a id="signal-name"></a>

#### `name`

```python
name: str
```

信号名；表达式信号取算子名，端口信号取局部端口名。

实现位置：`packages/fly_ruler/python/fly_ruler_core/_core.pyi:25`

<a id="signal-path"></a>

#### `path`

```python
path: str
```

稳定路径，如 `Root.plant::mass`；表达式信号为空字符串。

实现位置：`packages/fly_ruler/python/fly_ruler_core/_core.pyi:30`

<a id="signal-kind"></a>

#### `kind`

```python
kind: str
```

信号种类名。

取值为 input、state、dstate、param、output、system_input、system_output、expr 或 const。

实现位置：`packages/fly_ruler/python/fly_ruler_core/_core.pyi:35`

<a id="signal-dim"></a>

#### `dim`

```python
dim: list[int]
```

形状的各维长度；标量为空列表。

实现位置：`packages/fly_ruler/python/fly_ruler_core/_core.pyi:44`

<a id="signal-dtype"></a>

#### `dtype`

```python
dtype: str
```

数据类型名，如 Float。

实现位置：`packages/fly_ruler/python/fly_ruler_core/_core.pyi:49`

<a id="signal-unit"></a>

#### `unit`

```python
unit: str
```

单位字符串；未声明时为空字符串。

实现位置：`packages/fly_ruler/python/fly_ruler_core/_core.pyi:54`

<a id="signal-description"></a>

#### `description`

```python
description: str
```

端口描述；未声明时为空字符串。

实现位置：`packages/fly_ruler/python/fly_ruler_core/_core.pyi:59`

<a id="signal-default_value"></a>

#### `default_value`

```python
default_value: str | None
```

参数默认值的 JSON 文本；无默认值或其他信号为 None。

实现位置：`packages/fly_ruler/python/fly_ruler_core/_core.pyi:64`

<a id="signal-manifold"></a>

#### `manifold`

```python
manifold: str | None
```

流形名，如 Euclidean 或 SO3；未声明时为 None。

实现位置：`packages/fly_ruler/python/fly_ruler_core/_core.pyi:69`

<a id="signal-t"></a>

#### `T`

```python
T: PySignal
```

该信号的转置表达式信号（transpose 算子）。

实现位置：`packages/fly_ruler/python/fly_ruler_core/_core.pyi:74`

<a id="signal-to_expr_dict"></a>

#### `to_expr_dict`

```python
def to_expr_dict() -> dict[str, Any]
```

把信号导出为带局部引用的紧凑 DAG 文档。

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>dict[str, Any]</code> | 含 kind="dag"、version、root 与 nodes 的表达式文档。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/_core.pyi:78`

实现位置：`packages/fly_ruler/python/fly_ruler_core/_core.pyi:17`

<a id="blockhandle"></a>

### `BlockHandle`

```python
class BlockHandle
```

`end_block()` 返回的块句柄，按端口名访问该块的信号。

**运算符**

| 运算符 | 方法 | 说明 |
| --- | --- | --- |
| <code>[]</code> | <code>&#95;&#95;getitem&#95;&#95;</code> | 按端口名取出该块的信号。 |

<a id="blockhandle-path"></a>

#### `path`

```python
path: str
```

块的稳定路径。

实现位置：`packages/fly_ruler/python/fly_ruler_core/_core.pyi:189`

实现位置：`packages/fly_ruler/python/fly_ruler_core/_core.pyi:185`

<a id="subsystemhandle"></a>

### `SubsystemHandle`

```python
class SubsystemHandle
```

`end_subsystem()` 返回的子系统句柄，暴露其公开输入与输出端口。

**运算符**

| 运算符 | 方法 | 说明 |
| --- | --- | --- |
| <code>[]</code> | <code>&#95;&#95;getitem&#95;&#95;</code> | 按端口名取出子系统暴露的信号。 |

<a id="subsystemhandle-path"></a>

#### `path`

```python
path: str
```

子系统的稳定路径。

实现位置：`packages/fly_ruler/python/fly_ruler_core/_core.pyi:215`

<a id="subsystemhandle-name"></a>

#### `name`

```python
name: str
```

子系统名。

实现位置：`packages/fly_ruler/python/fly_ruler_core/_core.pyi:220`

实现位置：`packages/fly_ruler/python/fly_ruler_core/_core.pyi:211`

<a id="numericvalue"></a>

### `NumericValue`

```python
type NumericValue = ArrayLike
```

可转换为实数或布尔数组的常量；限零至二维，不接受字符串、复数或对象数组。

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/types.py:27`

<a id="expressionvalue"></a>

### `ExpressionValue`

```python
type ExpressionValue = Signal | NumericValue
```

一个符号 Signal 或数值常量；不会把未知对象视为标量。

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/types.py:29`

<a id="arrayvalue"></a>

### `ArrayValue`

```python
type ArrayValue = NumericValue | Sequence[object]
```

vector/matrix 构造输入；额外允许含 Signal 的规则 Python 序列，由 FFI 校验元素。

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/types.py:31`
