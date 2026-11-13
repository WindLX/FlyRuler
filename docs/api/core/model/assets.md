# fly_ruler_core.model.assets

> 本页由 `fr-docs gen-api` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

模型资产所有权与载荷引用；不持有声明期全局数组。

## 公开成员

| 名称                            | 类型     | 定义位置 |
| ------------------------------- | -------- | -------- |
| [`SourceAssets`](#sourceassets) | 类       | 本页     |
| [`AssetArrays`](#assetarrays)   | 类型别名 | 本页     |

## 定义

<a id="sourceassets"></a>

### `SourceAssets`

```python
class SourceAssets(source: AssetArrays)
```

拥有与调用方隔离、底层存储不可写的模型数组快照。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>source</code> | <code>AssetArrays</code> | <code>—</code> | 本次声明或恢复提供的资产映射，不保留可写别名。 |

**运算符**

| 运算符             | 方法                                     | 说明 |
| ------------------ | ---------------------------------------- | ---- |
| <code>len()</code> | <code>&#95;&#95;len&#95;&#95;</code>     | —    |
| <code>迭代</code>  | <code>&#95;&#95;iter&#95;&#95;</code>    | —    |
| <code>[]</code>    | <code>&#95;&#95;getitem&#95;&#95;</code> | —    |

<a id="sourceassets-__init__"></a>

#### `__init__`

```python
def __init__(source: AssetArrays) -> None
```

复制源映射，将每个数组转为不可写底层存储。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>source</code> | <code>AssetArrays</code> | <code>—</code> | 数值资产映射；不保留调用方的可写数组别名。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/assets.py:218`

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/assets.py:211`

<a id="assetarrays"></a>

### `AssetArrays`

```python
type AssetArrays = Mapping[str, NDArray[np.generic]]
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/assets.py:16`
