# fly_ruler_core.compilation

> 本页由 `fr-docs gen-api` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

声明表达式规模预算；运行环境负责进程内存限制。

## 公开成员

| 名称                                    | 类型 | 定义位置 |
| --------------------------------------- | ---- | -------- |
| [`BuildBudgetError`](#buildbudgeterror) | 类   | 本页     |
| [`BuildLimits`](#buildlimits)           | 类   | 本页     |
| [`build_limits`](#build_limits)         | 函数 | 本页     |

## 定义

<a id="buildbudgeterror"></a>

### `BuildBudgetError`

```python
class BuildBudgetError(ValueError)
```

Declaration expansion exceeds the configured build budget.

实现位置：`packages/fly_ruler/python/fly_ruler_core/_core.pyi:14`

<a id="buildlimits"></a>

### `BuildLimits`

```python
class BuildLimits(max_expression_nodes: int = 1000000, max_expression_depth: int = 512, max_total_nodes: int = 20000000)
```

Budgets applied before cloning declaration expression operands.

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>max_expression_nodes</code> | <code>int</code> | <code>1000000</code> | Largest expanded expression, including wrappers. |
| <code>max_expression_depth</code> | <code>int</code> | <code>512</code> | Largest expression-tree depth. |
| <code>max_total_nodes</code> | <code>int</code> | <code>20000000</code> | Cumulative projected construction/copy work per build; counts repeated occurrences, not unique expression IDs or live bytes. |

<a id="buildlimits-max_expression_nodes"></a>

#### `max_expression_nodes`

```python
max_expression_nodes: int = 1000000
```

Maximum expanded nodes in one expression.

实现位置：`packages/fly_ruler/python/fly_ruler_core/compilation.py:25`

<a id="buildlimits-max_expression_depth"></a>

#### `max_expression_depth`

```python
max_expression_depth: int = 512
```

Maximum depth, including transparent signal wrappers.

实现位置：`packages/fly_ruler/python/fly_ruler_core/compilation.py:27`

<a id="buildlimits-max_total_nodes"></a>

#### `max_total_nodes`

```python
max_total_nodes: int = 20000000
```

Maximum cumulative projected expansion/copy nodes per System.build().

实现位置：`packages/fly_ruler/python/fly_ruler_core/compilation.py:29`

<a id="buildlimits-__init__"></a>

#### `__init__`

```python
def __init__(max_expression_nodes: int = 1000000, max_expression_depth: int = 512, max_total_nodes: int = 20000000) -> None
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/compilation.py`

实现位置：`packages/fly_ruler/python/fly_ruler_core/compilation.py:14`

<a id="build_limits"></a>

### `build_limits`

```python
def build_limits(limits: BuildLimits) -> Generator[None]
```

Apply declaration budgets to builds in this context, restoring on exit.

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>limits</code> | <code>BuildLimits</code> | <code>—</code> | Explicit limits; numerical model configuration is unchanged. |

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>Generator[None]</code> | 用于 <code>with</code> 的预算策略上下文管理器。 |

**生成**

| 类型 | 说明 |
| --- | --- |
| <code>Generator[None]</code> | Nothing; call the existing <code>System.build</code> inside the context. |

实现位置：`packages/fly_ruler/python/fly_ruler_core/compilation.py:48`
