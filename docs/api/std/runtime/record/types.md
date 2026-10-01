# fly_ruler_std.runtime.record.types

> 本页由 `docs/scripts/gen_api_reference.py` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

记录子包共用的类型别名。

`RecordKind` 枚举变量空间类别，`RecordValue` 覆盖用户可传入的取值形式， `JsonValue` / `JsonObject` 描述元数据可序列化的 JSON 结构。

## 公开成员

| 名称                          | 类型     | 定义位置 |
| ----------------------------- | -------- | -------- |
| [`RecordKind`](#recordkind)   | 类型别名 | 本页     |
| [`ArrayLike`](#arraylike)     | 类型别名 | 本页     |
| [`RecordValue`](#recordvalue) | 类型别名 | 本页     |
| [`RecordArray`](#recordarray) | 类型别名 | 本页     |
| [`JsonValue`](#jsonvalue)     | 类型别名 | 本页     |
| [`JsonObject`](#jsonobject)   | 类型别名 | 本页     |

## 定义

<a id="recordkind"></a>

### `RecordKind`

```python
type RecordKind = Literal['x', 'xd', 'y', 'u', 'p', 'effect']
```

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/record/types.py:15`

<a id="arraylike"></a>

### `ArrayLike`

```python
type ArrayLike = np.ndarray | Sequence[float] | Sequence[Sequence[float]] | float | int
```

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/record/types.py:17`

<a id="recordvalue"></a>

### `RecordValue`

```python
type RecordValue = ArrayLike | Mapping[str, ArrayLike] | None
```

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/record/types.py:18`

<a id="recordarray"></a>

### `RecordArray`

```python
type RecordArray = NumpyArray
```

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/record/types.py:19`

<a id="jsonvalue"></a>

### `JsonValue`

```python
type JsonValue = str | int | float | bool | None | list['JsonValue'] | dict[str, 'JsonValue']
```

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/record/types.py:21`

<a id="jsonobject"></a>

### `JsonObject`

```python
type JsonObject = dict[str, JsonValue]
```

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/record/types.py:24`
