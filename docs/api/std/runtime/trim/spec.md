# fly_ruler_std.runtime.trim.spec

> 本页由 `docs/scripts/gen_api_reference.py` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

配平规格数据结构。

## 公开成员

| 名称                                                  | 类型     | 定义位置 |
| ----------------------------------------------------- | -------- | -------- |
| [`ConstraintValue`](#constraintvalue)                 | 类型别名 | 本页     |
| [`OptionalConstraintValue`](#optionalconstraintvalue) | 类型别名 | 本页     |
| [`BoundValue`](#boundvalue)                           | 类型别名 | 本页     |
| [`TrimSpec`](#trimspec)                               | 类       | 本页     |

## 定义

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

<a id="boundvalue"></a>

### `BoundValue`

```python
type BoundValue = float | np.ndarray | None
```

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/trim/spec.py:13`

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
