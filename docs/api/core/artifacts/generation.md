# fly_ruler_core.artifacts.generation

> 本页由 `fr-docs-dev gen-api` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

与原始生成操作耗时分离的持久化生成决策。

## 公开成员

| 名称                                          | 类型 | 定义位置 |
| --------------------------------------------- | ---- | -------- |
| [`BlockRepresentation`](#blockrepresentation) | 类   | 本页     |

## 定义

<a id="blockrepresentation"></a>

### `BlockRepresentation`

```python
class BlockRepresentation
```

一个 Block 的实际 CasADi 表示选择、裁切结果和决策依据。

<a id="blockrepresentation-path"></a>

#### `path`

```python
path: str
```

Block 完整路径。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/generation.py:13`

<a id="blockrepresentation-mode"></a>

#### `mode`

```python
mode: Literal['mx', 'sx']
```

实际选择的图表示。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/generation.py:15`

<a id="blockrepresentation-source"></a>

#### `source`

```python
source: str
```

选择来源，例如 override 或 default。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/generation.py:17`

<a id="blockrepresentation-reason"></a>

#### `reason`

```python
reason: str
```

实际选择的解释。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/generation.py:19`

<a id="blockrepresentation-cost"></a>

#### `cost`

```python
cost: int
```

预计标量成本；-1 表示生成器无法估算。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/generation.py:21`

<a id="blockrepresentation-budget"></a>

#### `budget`

```python
budget: int
```

本次选择所用的 SX 成本预算。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/generation.py:23`

<a id="blockrepresentation-pruned"></a>

#### `pruned`

```python
pruned: bool = False
```

此 Block 是否未进入实际执行。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/generation.py:25`

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/generation.py:9`
