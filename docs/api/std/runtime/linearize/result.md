# fly_ruler_std.runtime.linearize.result

> 本页由 `docs/scripts/gen_api_reference.py` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

线性化结果容器。

## 公开成员

| 名称                                          | 类型 | 定义位置 |
| --------------------------------------------- | ---- | -------- |
| [`LinearizationResult`](#linearizationresult) | 类   | 本页     |

## 定义

<a id="linearizationresult"></a>

### `LinearizationResult`

```python
class LinearizationResult(success: bool, x_op: NumpyArray, u_op: NumpyArray, y_op: NumpyArray, x_dot_op: NumpyArray, A: NumpyArray, B: NumpyArray, C: NumpyArray, D: NumpyArray, x_keys: list[str], u_keys: list[str], y_keys: list[str], dt: float, use_state_transform: bool = False, T: NumpyArray | None = None, state_mapping: dict[str, str] | None = None)
```

线性化求解结果。

**运算符**

| 运算符              | 方法                  | 说明 |
| ------------------- | --------------------- | ---- |
| <code>repr()</code> | <code>**repr**</code> | —    |

<a id="linearizationresult-success"></a>

#### `success`

```python
success: bool
```

线性化是否成功。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/linearize/result.py:14`

<a id="linearizationresult-x_op"></a>

#### `x_op`

```python
x_op: NumpyArray
```

操作点连续状态向量，一维扁平数组，顺序与 `x_keys` 一致。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/linearize/result.py:17`

<a id="linearizationresult-u_op"></a>

#### `u_op`

```python
u_op: NumpyArray
```

操作点输入向量，一维扁平数组，顺序与 `u_keys` 一致。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/linearize/result.py:20`

<a id="linearizationresult-y_op"></a>

#### `y_op`

```python
y_op: NumpyArray
```

操作点输出向量，一维扁平数组，顺序与 `y_keys` 一致。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/linearize/result.py:23`

<a id="linearizationresult-x_dot_op"></a>

#### `x_dot_op`

```python
x_dot_op: NumpyArray
```

操作点的连续状态导数，一维扁平数组。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/linearize/result.py:26`

<a id="linearizationresult-a"></a>

#### `A`

```python
A: NumpyArray
```

状态矩阵，形状 `(num_states, num_states)`。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/linearize/result.py:29`

<a id="linearizationresult-b"></a>

#### `B`

```python
B: NumpyArray
```

输入矩阵，形状 `(num_states, num_inputs)`。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/linearize/result.py:32`

<a id="linearizationresult-c"></a>

#### `C`

```python
C: NumpyArray
```

输出矩阵，形状 `(num_outputs, num_states)`。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/linearize/result.py:35`

<a id="linearizationresult-d"></a>

#### `D`

```python
D: NumpyArray
```

直通矩阵，形状 `(num_outputs, num_inputs)`。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/linearize/result.py:38`

<a id="linearizationresult-x_keys"></a>

#### `x_keys`

```python
x_keys: list[str]
```

被线性化的连续状态完整路径列表。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/linearize/result.py:41`

<a id="linearizationresult-u_keys"></a>

#### `u_keys`

```python
u_keys: list[str]
```

被线性化的输入完整路径列表。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/linearize/result.py:44`

<a id="linearizationresult-y_keys"></a>

#### `y_keys`

```python
y_keys: list[str]
```

被线性化的输出完整路径列表。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/linearize/result.py:47`

<a id="linearizationresult-dt"></a>

#### `dt`

```python
dt: float
```

线性化模型的采样周期，单位秒。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/linearize/result.py:50`

<a id="linearizationresult-use_state_transform"></a>

#### `use_state_transform`

```python
use_state_transform: bool = False
```

是否应用了状态变换，默认 `False`。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/linearize/result.py:53`

<a id="linearizationresult-t"></a>

#### `T`

```python
T: NumpyArray | None = field(default=None)
```

状态变换矩阵；未变换时为 `None`。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/linearize/result.py:56`

<a id="linearizationresult-state_mapping"></a>

#### `state_mapping`

```python
state_mapping: dict[str, str] | None = None
```

状态变换映射 `{状态路径: 输出路径}`；未变换时为 `None`。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/linearize/result.py:59`

<a id="linearizationresult-num_states"></a>

#### `num_states`

```python
num_states: int
```

连续状态维数，取 `A` 的行数。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/linearize/result.py:63`

<a id="linearizationresult-num_inputs"></a>

#### `num_inputs`

```python
num_inputs: int
```

输入维数，取 `B` 的列数。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/linearize/result.py:68`

<a id="linearizationresult-num_outputs"></a>

#### `num_outputs`

```python
num_outputs: int
```

输出维数，取 `C` 的行数。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/linearize/result.py:73`

<a id="linearizationresult-__init__"></a>

#### `__init__`

```python
def __init__(success: bool, x_op: NumpyArray, u_op: NumpyArray, y_op: NumpyArray, x_dot_op: NumpyArray, A: NumpyArray, B: NumpyArray, C: NumpyArray, D: NumpyArray, x_keys: list[str], u_keys: list[str], y_keys: list[str], dt: float, use_state_transform: bool = False, T: NumpyArray | None = None, state_mapping: dict[str, str] | None = None) -> None
```

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/linearize/result.py`

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/linearize/result.py:10`
