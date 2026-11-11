# fly_ruler_core.api.build_limits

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

声明表达式的实际 DAG 节点数或依赖深度超过配置预算。

实现位置：`packages/fly_ruler/python/fly_ruler_core/_core.pyi:14`

<a id="buildlimits"></a>

### `BuildLimits`

```python
class BuildLimits(max_expression_nodes: int = 1000000, max_expression_depth: int = 512, max_total_nodes: int = 20000000)
```

声明表达式的实际 DAG 规模预算。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>max_expression_nodes</code> | <code>int</code> | <code>1000000</code> | 单个已登记表达式根可达的去重节点上限，包含信号包装。 |
| <code>max_expression_depth</code> | <code>int</code> | <code>512</code> | 依赖深度上限，包含信号包装。 |
| <code>max_total_nodes</code> | <code>int</code> | <code>20000000</code> | 每次构建累计新建声明节点上限，包含丢弃的临时节点； 共享子图与句柄克隆不重复计数。封口时也核对 IR 保留节点总量； 不代表内存字节数。 |

<a id="buildlimits-max_expression_nodes"></a>

#### `max_expression_nodes`

```python
max_expression_nodes: int = 1000000
```

单个已登记表达式根可达的实际节点上限。

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/build_limits.py:26`

<a id="buildlimits-max_expression_depth"></a>

#### `max_expression_depth`

```python
max_expression_depth: int = 512
```

最大依赖深度，包含透明信号包装。

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/build_limits.py:28`

<a id="buildlimits-max_total_nodes"></a>

#### `max_total_nodes`

```python
max_total_nodes: int = 20000000
```

每次 System.build() 的累计新建声明节点上限。

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/build_limits.py:30`

<a id="buildlimits-__init__"></a>

#### `__init__`

```python
def __init__(max_expression_nodes: int = 1000000, max_expression_depth: int = 512, max_total_nodes: int = 20000000) -> None
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/build_limits.py`

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/build_limits.py:14`

<a id="build_limits"></a>

### `build_limits`

```python
def build_limits(limits: BuildLimits) -> Generator[None]
```

为上下文中新启动的构建设置预算，退出时恢复外层策略。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>limits</code> | <code>BuildLimits</code> | <code>—</code> | 显式声明预算，不改变模型数值配置。 |

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>Generator[None]</code> | 用于 <code>with</code> 的预算策略上下文管理器。 |

**生成**

| 类型 | 说明 |
| --- | --- |
| <code>Generator[None]</code> | 无返回值；在上下文中调用原有 <code>System.build</code>。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/build_limits.py:49`
