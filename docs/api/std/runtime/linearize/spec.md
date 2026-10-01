# fly_ruler_std.runtime.linearize.spec

> 本页由 `docs/scripts/gen_api_reference.py` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

线性化规格定义。

## 公开成员

| 名称                                      | 类型 | 定义位置 |
| ----------------------------------------- | ---- | -------- |
| [`LinearizationSpec`](#linearizationspec) | 类   | 本页     |

## 定义

<a id="linearizationspec"></a>

### `LinearizationSpec`

```python
class LinearizationSpec(BaseModel)
```

线性化规格。

<a id="linearizationspec-x_op"></a>

#### `x_op`

```python
x_op: dict[str, float | list[float]] = {}
```

状态操作点 `{完整状态路径: 值}`，未指定的维度补零。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/linearize/spec.py:13`

<a id="linearizationspec-u_op"></a>

#### `u_op`

```python
u_op: dict[str, float | list[float]] = {}
```

输入操作点 `{完整输入路径: 值}`。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/linearize/spec.py:19`

<a id="linearizationspec-p_override"></a>

#### `p_override`

```python
p_override: dict[str, Any] = {}
```

参数覆盖 `{完整参数路径: 值}`，支持标量、列表与嵌套列表；默认使用编译时的值。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/linearize/spec.py:25`

<a id="linearizationspec-x_keys"></a>

#### `x_keys`

```python
x_keys: list[str] | None
```

要线性化的完整状态路径；`None` 表示全选。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/linearize/spec.py:34`

<a id="linearizationspec-u_keys"></a>

#### `u_keys`

```python
u_keys: list[str] | None
```

要线性化的完整输入路径；`None` 表示全选。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/linearize/spec.py:39`

<a id="linearizationspec-y_keys"></a>

#### `y_keys`

```python
y_keys: list[str] | None
```

要线性化的完整输出路径；`None` 表示全选。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/linearize/spec.py:44`

<a id="linearizationspec-state_mapping"></a>

#### `state_mapping`

```python
state_mapping: dict[str, str] = {}
```

状态变换 `{完整状态路径: 完整输出路径}`。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/linearize/spec.py:49`

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/linearize/spec.py:10`
