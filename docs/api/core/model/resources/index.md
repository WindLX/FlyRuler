# fly_ruler_core.model.resources

> 本页由 `fr-docs gen-api` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

后端无关的模型资源契约。

## 公开成员

| 名称                                      | 类型 | 定义位置 |
| ----------------------------------------- | ---- | -------- |
| [`PreparedResources`](#preparedresources) | 类   | 本页     |

## 定义

<a id="preparedresources"></a>

### `PreparedResources`

```python
class PreparedResources
```

完整模型的准备资源；查询返回独立投影，不暴露内部可变容器。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>payloads</code> | <code>Mapping[str, Mapping[str, object]]</code> | <code>—</code> | 完整资源路径到源声明与规范数学准备结果的映射。 |

**运算符**

| 运算符             | 方法                                     | 说明 |
| ------------------ | ---------------------------------------- | ---- |
| <code>[]</code>    | <code>&#95;&#95;getitem&#95;&#95;</code> | —    |
| <code>迭代</code>  | <code>&#95;&#95;iter&#95;&#95;</code>    | —    |
| <code>len()</code> | <code>&#95;&#95;len&#95;&#95;</code>     | —    |

<a id="preparedresources-to_dict"></a>

#### `to_dict`

```python
def to_dict() -> dict[str, dict[str, object]]
```

返回可独立修改的完整资源投影。

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>dict[str, dict[str, object]]</code> | 按完整路径索引的 JSON 安全字典；修改不影响模型资源。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/resources/_prepared.py:53`

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/resources/_prepared.py:25`
