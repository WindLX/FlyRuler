# fly_ruler_std.runtime.trim.result

> 本页由 `docs/scripts/gen_api_reference.py` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

配平结果数据结构。

## 公开成员

| 名称                        | 类型 | 定义位置 |
| --------------------------- | ---- | -------- |
| [`TrimResult`](#trimresult) | 类   | 本页     |

## 定义

<a id="trimresult"></a>

### `TrimResult`

```python
class TrimResult(NamedTuple)
```

配平求解结果，含最优状态、输入、输出与求解统计。

**运算符**

| 运算符              | 方法                  | 说明 |
| ------------------- | --------------------- | ---- |
| <code>repr()</code> | <code>**repr**</code> | —    |

<a id="trimresult-success"></a>

#### `success`

```python
success: bool
```

求解器是否收敛。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/trim/result.py:13`

<a id="trimresult-x_opt"></a>

#### `x_opt`

```python
x_opt: NumpyArray
```

最优连续状态向量，一维扁平数组，顺序与 `x_keys` 一致。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/trim/result.py:16`

<a id="trimresult-u_opt"></a>

#### `u_opt`

```python
u_opt: NumpyArray
```

最优输入向量，一维扁平数组，顺序与 `u_keys` 一致。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/trim/result.py:19`

<a id="trimresult-y_opt"></a>

#### `y_opt`

```python
y_opt: NumpyArray
```

最优输出向量，一维扁平数组，顺序与 `y_keys` 一致。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/trim/result.py:22`

<a id="trimresult-x_dot_opt"></a>

#### `x_dot_opt`

```python
x_dot_opt: NumpyArray
```

最优点的连续状态导数，一维扁平数组。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/trim/result.py:25`

<a id="trimresult-stats"></a>

#### `stats`

```python
stats: dict[str, object]
```

求解器返回的原始统计信息。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/trim/result.py:28`

<a id="trimresult-x_keys"></a>

#### `x_keys`

```python
x_keys: list[str]
```

连续状态的完整路径列表。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/trim/result.py:31`

<a id="trimresult-u_keys"></a>

#### `u_keys`

```python
u_keys: list[str]
```

输入的完整路径列表。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/trim/result.py:34`

<a id="trimresult-y_keys"></a>

#### `y_keys`

```python
y_keys: list[str]
```

输出的完整路径列表。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/trim/result.py:37`

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/trim/result.py:10`
