# fly_ruler_core.codegen.python.expression_program

> 本页由 `docs/scripts/gen_api_reference.py` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

把 IR 表达式树整理成确定性的 block 局部 SSA 程序。

FlyRuler 的建模 API 用 `expr_id` 保留表达式身份，但持久化的 IR 是有意设计成树的：每个 Block 输出都带一份计算它所需的完整表达式副本。若逐个输出递归降级，共享的大气数据、插值表与力计算会在生成的 Python 源码和 JAX trace 里被重复展开。

本模块把同一个 Block 执行阶段的全部根节点转成紧凑的 SSA 程序，`expr_id` 只用来避免重复访问同一棵副本子树。公共子表达式消重改用语义 SHA-256 指纹，因此两次独立建模会话产生相同的程序，也与刻意忽略会话内表达式 ID 的 artifact key 保持兼容。

## 公开成员

| 名称                                                    | 类型 | 定义位置 |
| ------------------------------------------------------- | ---- | -------- |
| [`ExpressionBinding`](#expressionbinding)               | 类   | 本页     |
| [`ExpressionResult`](#expressionresult)                 | 类   | 本页     |
| [`ExpressionProgram`](#expressionprogram)               | 类   | 本页     |
| [`LoweredAssignment`](#loweredassignment)               | 类   | 本页     |
| [`LoweredResult`](#loweredresult)                       | 类   | 本页     |
| [`LoweredExpressionProgram`](#loweredexpressionprogram) | 类   | 本页     |
| [`build_expression_program`](#build_expression_program) | 函数 | 本页     |

## 定义

<a id="expressionbinding"></a>

### `ExpressionBinding`

```python
class ExpressionBinding(name: str, operation: str, shape: tuple[int, ...], node: PyExprNode)
```

降级前的一条拓扑有序 SSA 赋值。

<a id="expressionbinding-name"></a>

#### `name`

```python
name: str
```

SSA 变量名，由序号与安全化的算子名拼成。

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/python/expression_program.py:29`

<a id="expressionbinding-operation"></a>

#### `operation`

```python
operation: str
```

产生该赋值的表达式算子名。

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/python/expression_program.py:31`

<a id="expressionbinding-shape"></a>

#### `shape`

```python
shape: tuple[int, ...]
```

该赋值结果的形状。

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/python/expression_program.py:33`

<a id="expressionbinding-node"></a>

#### `node`

```python
node: PyExprNode
```

产生该赋值的原始 IR 表达式节点。

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/python/expression_program.py:35`

<a id="expressionbinding-__init__"></a>

#### `__init__`

```python
def __init__(name: str, operation: str, shape: tuple[int, ...], node: PyExprNode) -> None
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/python/expression_program.py`

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/python/expression_program.py:25`

<a id="expressionresult"></a>

### `ExpressionResult`

```python
class ExpressionResult(target: str, node: PyExprNode, reference: str | None)
```

一个 Block 结果根节点，以及它共享的临时变量（若有）。

<a id="expressionresult-target"></a>

#### `target`

```python
target: str
```

结果在 Block 中的目标路径。

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/python/expression_program.py:43`

<a id="expressionresult-node"></a>

#### `node`

```python
node: PyExprNode
```

结果对应的 IR 表达式节点。

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/python/expression_program.py:45`

<a id="expressionresult-reference"></a>

#### `reference`

```python
reference: str | None
```

该结果复用到的 SSA 变量名；没有共享节点时为 `None`。

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/python/expression_program.py:47`

<a id="expressionresult-__init__"></a>

#### `__init__`

```python
def __init__(target: str, node: PyExprNode, reference: str | None) -> None
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/python/expression_program.py`

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/python/expression_program.py:39`

<a id="expressionprogram"></a>

### `ExpressionProgram`

```python
class ExpressionProgram(bindings: tuple[ExpressionBinding, ...], results: tuple[ExpressionResult, ...], references: Mapping[str, str])
```

同一 Block 阶段内全部结果共享的确定性 SSA 图。

<a id="expressionprogram-bindings"></a>

#### `bindings`

```python
bindings: tuple[ExpressionBinding, ...]
```

按拓扑序排列的 SSA 赋值。

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/python/expression_program.py:55`

<a id="expressionprogram-results"></a>

#### `results`

```python
results: tuple[ExpressionResult, ...]
```

该阶段每个结果根节点的落点。

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/python/expression_program.py:57`

<a id="expressionprogram-references"></a>

#### `references`

```python
references: Mapping[str, str]
```

`expr_id` 到可复用 SSA 变量名的只读映射。

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/python/expression_program.py:59`

<a id="expressionprogram-__init__"></a>

#### `__init__`

```python
def __init__(bindings: tuple[ExpressionBinding, ...], results: tuple[ExpressionResult, ...], references: Mapping[str, str]) -> None
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/python/expression_program.py`

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/python/expression_program.py:51`

<a id="loweredassignment"></a>

### `LoweredAssignment`

```python
class LoweredAssignment(name: str, operation: str, shape: tuple[int, ...], code: str)
```

一条 SSA 赋值在后端源码中的写法。

<a id="loweredassignment-name"></a>

#### `name`

```python
name: str
```

SSA 变量名。

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/python/expression_program.py:67`

<a id="loweredassignment-operation"></a>

#### `operation`

```python
operation: str
```

产生该赋值的表达式算子名。

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/python/expression_program.py:69`

<a id="loweredassignment-shape"></a>

#### `shape`

```python
shape: tuple[int, ...]
```

该赋值结果的形状。

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/python/expression_program.py:71`

<a id="loweredassignment-code"></a>

#### `code`

```python
code: str
```

计算该赋值的后端源码表达式。

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/python/expression_program.py:73`

<a id="loweredassignment-__init__"></a>

#### `__init__`

```python
def __init__(name: str, operation: str, shape: tuple[int, ...], code: str) -> None
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/python/expression_program.py`

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/python/expression_program.py:63`

<a id="loweredresult"></a>

### `LoweredResult`

```python
class LoweredResult(target: str, code: str)
```

填充一个 Block 结果项所需的后端源码。

<a id="loweredresult-target"></a>

#### `target`

```python
target: str
```

结果在 Block 中的目标路径。

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/python/expression_program.py:81`

<a id="loweredresult-code"></a>

#### `code`

```python
code: str
```

写回该结果的后端源码表达式。

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/python/expression_program.py:83`

<a id="loweredresult-__init__"></a>

#### `__init__`

```python
def __init__(target: str, code: str) -> None
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/python/expression_program.py`

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/python/expression_program.py:77`

<a id="loweredexpressionprogram"></a>

### `LoweredExpressionProgram`

```python
class LoweredExpressionProgram(assignments: tuple[LoweredAssignment, ...], results: tuple[LoweredResult, ...])
```

具体 lowering 返回、可直接交给模板的表达式程序。

<a id="loweredexpressionprogram-assignments"></a>

#### `assignments`

```python
assignments: tuple[LoweredAssignment, ...]
```

按拓扑序排列的后端赋值。

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/python/expression_program.py:91`

<a id="loweredexpressionprogram-results"></a>

#### `results`

```python
results: tuple[LoweredResult, ...]
```

每个结果项对应的后端源码。

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/python/expression_program.py:93`

<a id="loweredexpressionprogram-__init__"></a>

#### `__init__`

```python
def __init__(assignments: tuple[LoweredAssignment, ...], results: tuple[LoweredResult, ...]) -> None
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/python/expression_program.py`

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/python/expression_program.py:87`

<a id="build_expression_program"></a>

### `build_expression_program`

```python
def build_expression_program(roots: Sequence[tuple[str, PyExprNode]]) -> ExpressionProgram
```

对同一 Block 阶段的表达式根节点做去重与拓扑排序。

嵌套访问器把规范化集中在一处：物理信号由完整路径与元数据共同标识；路径为空、且带内层表达式的信号是透明的，直接继承内层表达式的指纹；关键字参数按键名排序，位置参数保持原顺序，与算子语义一致。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>roots</code> | <code>Sequence[tuple[str, PyExprNode]]</code> | <code>—</code> | 该阶段每个结果的目标名与 IR 表达式根节点，按调用顺序给出。 |

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>ExpressionProgram</code> | 赋值按拓扑序排列、结果按输入顺序排列的 SSA 程序。 |

**异常**

| 类型                    | 说明                                   |
| ----------------------- | -------------------------------------- |
| <code>ValueError</code> | 表达式节点缺少算子名，或节点类型未知。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/python/expression_program.py:97`
