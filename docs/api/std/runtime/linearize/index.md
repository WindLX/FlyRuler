# fly_ruler_std.runtime.linearize

> 本页由 `fr-docs gen-api` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

线性化模块。

基于 CasADi 符号 Jacobian 计算编译模型的线性状态空间表示。支持状态变换（相似变换），使 LQR / 极点配置等设计工具可直接使用。

## 公开成员

| 名称                                          | 类型 | 定义位置 |
| --------------------------------------------- | ---- | -------- |
| [`LinearizationSpec`](#linearizationspec)     | 类   | 本页     |
| [`LinearizationSolver`](#linearizationsolver) | 类   | 本页     |
| [`LinearizationResult`](#linearizationresult) | 类   | 本页     |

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
x_keys: list[str] | None = None
```

要线性化的完整状态路径；`None` 表示全选。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/linearize/spec.py:34`

<a id="linearizationspec-u_keys"></a>

#### `u_keys`

```python
u_keys: list[str] | None = None
```

要线性化的完整输入路径；`None` 表示全选。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/linearize/spec.py:39`

<a id="linearizationspec-y_keys"></a>

#### `y_keys`

```python
y_keys: list[str] | None = None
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

<a id="linearizationsolver"></a>

### `LinearizationSolver`

```python
class LinearizationSolver(model: CasadiModel, spec: LinearizationSpec)
```

在操作点求 Jacobian 得到线性状态空间模型的求解器。

支持按 `x_keys`、`u_keys`、`y_keys` 选取变量子集，并可通过状态映射做相似变换。

```python
solver = LinearizationSolver(compiled_model, linearize_spec)
result = solver.solve()
```

<a id="linearizationsolver-__init__"></a>

#### `__init__`

```python
def __init__(model: CasadiModel, spec: LinearizationSpec)
```

保存模型与规格并校验后端、键名与变量尺寸。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>model</code> | <code>CasadiModel</code> | <code>—</code> | 以 <code>fr.backends.casadi</code> 后端编译的模型。 |
| <code>spec</code> | <code>LinearizationSpec</code> | <code>—</code> | 线性化规格，定义操作点、变量子集与可选状态映射。 |

**异常**

| 类型                   | 说明                                   |
| ---------------------- | -------------------------------------- |
| <code>TypeError</code> | 模型不是用 CasADi 后端编译的。         |
| <code>KeyError</code>  | 规格中的键不在模型对应的变量键集合中。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/linearize/solver.py:36`

<a id="linearizationsolver-model"></a>

#### `model`

```python
model = model
```

以 CasADi 后端编译的模型。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/linearize/solver.py:47`

<a id="linearizationsolver-spec"></a>

#### `spec`

```python
spec = spec
```

线性化规格。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/linearize/solver.py:49`

<a id="linearizationsolver-solve"></a>

#### `solve`

```python
def solve() -> LinearizationResult
```

在当前操作点线性化模型得到状态空间矩阵。

计算动态与输出对状态、输入的 Jacobian 得到 A、B、C、D，并按需应用状态映射的相似变换。

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>LinearizationResult</code> | 线性化结果，含操作点状态、输入、输出、状态导数、A、B、C、D 与元数据。 |

**异常**

| 类型                    | 说明                                              |
| ----------------------- | ------------------------------------------------- |
| <code>ValueError</code> | 操作点处 A、B、C、D、输出或状态导数出现非有限值。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/linearize/solver.py:132`

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/linearize/solver.py:23`

<a id="linearizationresult"></a>

### `LinearizationResult`

```python
class LinearizationResult(success: bool, x_op: NumpyArray, u_op: NumpyArray, y_op: NumpyArray, x_dot_op: NumpyArray, A: NumpyArray, B: NumpyArray, C: NumpyArray, D: NumpyArray, x_keys: list[str], u_keys: list[str], y_keys: list[str], dt: float, use_state_transform: bool = False, T: NumpyArray | None = None, state_mapping: dict[str, str] | None = None)
```

线性化求解结果。

**运算符**

| 运算符              | 方法                                  | 说明 |
| ------------------- | ------------------------------------- | ---- |
| <code>repr()</code> | <code>&#95;&#95;repr&#95;&#95;</code> | —    |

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
