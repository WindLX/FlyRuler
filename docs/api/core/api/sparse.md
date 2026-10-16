# fly_ruler_core.api.sparse

> 本页由 `fr-docs gen-api` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

静态 CSR 结构的声明句柄；动态系数仍是普通 Signal 输入。

## 公开成员

| 名称                              | 类型 | 定义位置 |
| --------------------------------- | ---- | -------- |
| [`SparsePattern`](#sparsepattern) | 类   | 本页     |

## 定义

<a id="sparsepattern"></a>

### `SparsePattern`

```python
class SparsePattern(resource: PyResource, shape: tuple[int, int], nnz: int)
```

由 `fr.resource.sparse_pattern` 声明的静态稀疏模式。

不包含矩阵系数。系数按规范 CSR 行序传入 `fr.math.sparse_matvec`，包括显式存储的零；未存储位置才是结构零。

<a id="sparsepattern-resource"></a>

#### `resource`

```python
resource: PyResource
```

持久化到 SystemIR 的资源引用。

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/sparse.py:16`

<a id="sparsepattern-shape"></a>

#### `shape`

```python
shape: tuple[int, int]
```

矩阵的行数与列数。

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/sparse.py:18`

<a id="sparsepattern-nnz"></a>

#### `nnz`

```python
nnz: int
```

显式存储的元素数，不随运行值改变。

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/sparse.py:20`

<a id="sparsepattern-__init__"></a>

#### `__init__`

```python
def __init__(resource: PyResource, shape: tuple[int, int], nnz: int) -> None
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/sparse.py`

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/sparse.py:8`
