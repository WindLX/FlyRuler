# fly_ruler_core.artifacts.optimization

> 本页由 `fr-docs-dev gen-api` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

生成时固定的逻辑根裁切结果，与运行实例和操作耗时无关。

## 公开成员

| 名称                                        | 类型 | 定义位置 |
| ------------------------------------------- | ---- | -------- |
| [`EntryOptimization`](#entryoptimization)   | 类   | 本页     |
| [`OptimizationReport`](#optimizationreport) | 类   | 本页     |

## 定义

<a id="entryoptimization"></a>

### `EntryOptimization`

```python
class EntryOptimization
```

一个计划入口实际采用的策略和保留根；不是底层节点统计。

<a id="entryoptimization-entry"></a>

#### `entry`

```python
entry: str
```

计划入口名称，例如 dynamics、transition 或 observe。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/optimization.py:17`

<a id="entryoptimization-strategy"></a>

#### `strategy`

```python
strategy: Literal['all', 'slice']
```

all 保留所有根，slice 按该入口的依赖闭包裁切。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/optimization.py:19`

<a id="entryoptimization-total"></a>

#### `total`

```python
total: int
```

模型全部逻辑表达式根的数量。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/optimization.py:21`

<a id="entryoptimization-roots"></a>

#### `roots`

```python
roots: tuple[ExpressionRoot, ...]
```

此入口实际保留的根，按完整身份排序。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/optimization.py:23`

<a id="entryoptimization-retained"></a>

#### `retained`

```python
retained: int
```

返回实际保留的逻辑根数量。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/optimization.py:27`

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/optimization.py:13`

<a id="optimizationreport"></a>

### `OptimizationReport`

```python
class OptimizationReport
```

确定目标的裁切事实；observe 即使关闭全局裁切仍使用依赖切片。

<a id="optimizationreport-enabled"></a>

#### `enabled`

```python
enabled: bool
```

生成时是否启用了可选的全局依赖裁切。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/optimization.py:36`

<a id="optimizationreport-removed_roots"></a>

#### `removed_roots`

```python
removed_roots: tuple[ExpressionRoot, ...]
```

所有入口均未保留的逻辑根；不是整个分支或 Block。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/optimization.py:38`

<a id="optimizationreport-entries"></a>

#### `entries`

```python
entries: tuple[EntryOptimization, ...]
```

实际生成策略的逐计划入口结果。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/optimization.py:40`

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/optimization.py:32`
