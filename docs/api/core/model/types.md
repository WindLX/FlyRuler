# fly_ruler_core.model.types

> 本页由 `fr-docs gen-api` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

## 公开成员

| 名称                                      | 类型     | 定义位置 |
| ----------------------------------------- | -------- | -------- |
| [`DType`](#dtype)                         | 类型别名 | 本页     |
| [`Dimension`](#dimension)                 | 类型别名 | 本页     |
| [`ManifoldType`](#manifoldtype)           | 类型别名 | 本页     |
| [`SO3Representation`](#so3representation) | 类型别名 | 本页     |
| [`SO3Integrator`](#so3integrator)         | 类型别名 | 本页     |

## 定义

<a id="dtype"></a>

### `DType`

```python
type DType = Literal['Float', 'Bool']
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/types.py:3`

<a id="dimension"></a>

### `Dimension`

```python
type Dimension = int | tuple[int, ...] | list[int]
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/types.py:5`

<a id="manifoldtype"></a>

### `ManifoldType`

```python
type ManifoldType = Literal['Euclidean', 'SO3']
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/types.py:7`

<a id="so3representation"></a>

### `SO3Representation`

```python
type SO3Representation = Literal['Quaternion', 'RotationMatrix']
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/types.py:8`

<a id="so3integrator"></a>

### `SO3Integrator`

```python
type SO3Integrator = Literal['rkmk', 'projected']
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/types.py:9`
