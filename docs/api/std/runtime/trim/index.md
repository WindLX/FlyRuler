# fly_ruler_std.runtime.trim

> 本页由 `docs/scripts/gen_api_reference.py` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

配平模块。

定点配平工具：

- TrimSpec: 配平目标配置
- TrimSolver: 配平求解器
- TrimResult: 配平结果

## 公开成员

| 名称                                                  | 类型     | 定义位置 |
| ----------------------------------------------------- | -------- | -------- |
| [`BoundValue`](#boundvalue)                           | 类型别名 | 本页     |
| [`ConstraintValue`](#constraintvalue)                 | 类型别名 | 本页     |
| [`OptionalConstraintValue`](#optionalconstraintvalue) | 类型别名 | 本页     |
| [`TrimSpec`](#trimspec)                               | 类       | 本页     |
| [`TrimSolver`](#trimsolver)                           | 类       | 本页     |
| [`TrimResult`](#trimresult)                           | 类       | 本页     |

## 定义

<a id="boundvalue"></a>

### `BoundValue`

```python
type BoundValue = float | np.ndarray | None
```

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/trim/spec.py:13`

<a id="constraintvalue"></a>

### `ConstraintValue`

```python
type ConstraintValue = float | np.ndarray
```

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/trim/spec.py:11`

<a id="optionalconstraintvalue"></a>

### `OptionalConstraintValue`

```python
type OptionalConstraintValue = ConstraintValue | None
```

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/trim/spec.py:12`

<a id="trimspec"></a>

### `TrimSpec`

```python
class TrimSpec(BaseModel)
```

配平目标规格，类似 Simulink 的 trim tool。

通过 `CompiledModel` 的 `x.keys` / `u.keys` / `y.keys` 完整路径精确引用任意 block 的任意端口，不接受短名称。

```python
spec = TrimSpec(
    state_derivative={"Root.rigid_body::vel_body": [0, 0, 0]},
    input_bounds={"Root::command": (-20, 20)},
    state_value={"Root.rigid_body::pos_ned": [0, 0, -1000]},
)
```

<a id="trimspec-model_config"></a>

#### `model_config`

```python
model_config = ConfigDict(arbitrary_types_allowed=True)
```

pydantic 模型配置，允许约束值使用任意数组类型。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/trim/spec.py:33`

<a id="trimspec-state_value"></a>

#### `state_value`

```python
state_value: Mapping[str, OptionalConstraintValue] = {}
```

状态固定值约束 `{完整状态路径: 值}`；值为 `None` 表示该状态完全自由。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/trim/spec.py:36`

<a id="trimspec-input_value"></a>

#### `input_value`

```python
input_value: Mapping[str, OptionalConstraintValue] = {}
```

输入固定值约束 `{完整输入路径: 值}`；值为 `None` 表示该输入完全自由。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/trim/spec.py:43`

<a id="trimspec-output_value"></a>

#### `output_value`

```python
output_value: Mapping[str, OptionalConstraintValue] = {}
```

输出固定值约束 `{完整输出路径: 值}`；值为 `None` 表示该输出完全自由。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/trim/spec.py:49`

<a id="trimspec-param_value"></a>

#### `param_value`

```python
param_value: Mapping[str, ConstraintValue] = {}
```

固定参数值 `{完整参数路径: 值}`；未指定的参数使用编译时的默认值。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/trim/spec.py:55`

<a id="trimspec-state_derivative"></a>

#### `state_derivative`

```python
state_derivative: Mapping[str, ConstraintValue] = {}
```

状态导数目标 `{完整状态路径: 目标值}`，只有出现的路径才会被约束。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/trim/spec.py:62`

<a id="trimspec-state_bounds"></a>

#### `state_bounds`

```python
state_bounds: Mapping[str, tuple[BoundValue, BoundValue]] = {}
```

状态范围约束 `{完整状态路径: (下界, 上界)}`，`None` 表示该侧无界。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/trim/spec.py:72`

<a id="trimspec-input_bounds"></a>

#### `input_bounds`

```python
input_bounds: Mapping[str, tuple[BoundValue, BoundValue]] = {}
```

输入范围约束 `{完整输入路径: (下界, 上界)}`，`None` 表示该侧无界。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/trim/spec.py:78`

<a id="trimspec-output_bounds"></a>

#### `output_bounds`

```python
output_bounds: Mapping[str, tuple[BoundValue, BoundValue]] = {}
```

输出范围约束 `{完整输出路径: (下界, 上界)}`，`None` 表示该侧无界。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/trim/spec.py:84`

<a id="trimspec-initial_guess"></a>

#### `initial_guess`

```python
initial_guess: Mapping[str, ConstraintValue | list[float]] = {}
```

初始猜测 `{完整路径: 值}`，格式同 `state_value`；未指定的 Euclidean 维度零初始化，SO3 状态使用 identity。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/trim/spec.py:91`

<a id="trimspec-objective_weights"></a>

#### `objective_weights`

```python
objective_weights: Mapping[Literal['u', 'x_dot'], float] = {'u': 0.01, 'x_dot': 0.01}
```

目标函数权重，键 `u` 对应输入项、`x_dot` 对应未约束导数项。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/trim/spec.py:103`

<a id="trimspec-solver_name"></a>

#### `solver_name`

```python
solver_name: str
```

CasADi NLP 求解器名称，例如 `ipopt`、`sqpmethod`。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/trim/spec.py:110`

<a id="trimspec-solver_opts"></a>

#### `solver_opts`

```python
solver_opts: Mapping[str, Any] = {}
```

求解器选项，与默认选项合并后传给 CasADi。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/trim/spec.py:115`

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/trim/spec.py:16`

<a id="trimsolver"></a>

### `TrimSolver`

```python
class TrimSolver(model: CompiledModel[CasadiArray], spec: TrimSpec)
```

基于 CasADi 与 IPOPT 的配平求解器。

为 SO3 状态自动添加与表示方式对应的流形约束，未显式给出的四元数与旋转矩阵初始猜测使用单位存储。

```python
solver = TrimSolver(compiled_model, trim_spec)
result = solver.solve(verbose=True)
```

<a id="trimsolver-__init__"></a>

#### `__init__`

```python
def __init__(model: CompiledModel[CasadiArray], spec: TrimSpec)
```

保存模型与规格并校验后端、键名与变量尺寸。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>model</code> | <code>CompiledModel[CasadiArray]</code> | <code>—</code> | 以 <code>fr.backends.casadi</code> 后端编译的模型。 |
| <code>spec</code> | <code>TrimSpec</code> | <code>—</code> | 配平规格，定义约束、边界、目标权重与求解器选项。 |

**异常**

| 类型                   | 说明                                   |
| ---------------------- | -------------------------------------- |
| <code>TypeError</code> | 模型不是用 CasADi 后端编译的。         |
| <code>KeyError</code>  | 规格中的键不在模型对应的变量键集合中。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/trim/solver.py:34`

<a id="trimsolver-model"></a>

#### `model`

```python
model = model
```

以 CasADi 后端编译的模型。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/trim/solver.py:45`

<a id="trimsolver-spec"></a>

#### `spec`

```python
spec = spec
```

配平规格。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/trim/solver.py:47`

<a id="trimsolver-solve"></a>

#### `solve`

```python
def solve(verbose: bool = False) -> TrimResult
```

构建并求解配平 NLP 问题。

约束来自状态、输入与输出的取值和边界、状态导数目标以及 SO3 流形；目标函数最小化输入平方与未约束状态导数的平方和。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>verbose</code> | <code>bool</code> | <code>False</code> | 是否打印 IPOPT 求解过程与计时信息。 |

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>TrimResult</code> | 配平结果，含最优状态、输入、数值评估得到的输出与状态导数及求解统计。 |

**异常**

| 类型 | 说明 |
| --- | --- |
| <code>ValueError</code> | 模型缺少向量布局、SO3 表示不受支持、SO3 初始值非法， 或初始猜测在目标、约束或雅可比上产生非有限值。 |
| <code>KeyError</code> | 约束中引用了不在任何变量切片中的键。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/trim/solver.py:114`

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/trim/solver.py:21`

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
