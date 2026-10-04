# fly_ruler_std.runtime.env

> 本页由 `fr-docs gen-api` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

FlyRuler 模型环境与状态容器。

公开入口：State — JAX PyTree 兼容的环境状态 dataclass。FlyRulerEnv / FlyRulerVectorizedEnv — 可扩展的单环境和定长批量基类。NumpyEnv — 直接执行 NumPy 编译模型，不加载 JAX。JaxEnv / JaxVectorizedEnv — 惰性加载 JAX 的标量/向量环境。CasADiEnv / CasADiVectorizedEnv — 转成 native NumPy/native batch 执行。

`reset` 对 `x` 和 `xd` 使用编译模型声明的状态默认值；显式提供的值覆盖相应默认。单环境向量采用一维布局，向量环境采用 `(B, n)` 布局且 B=1 时不压缩批次维。

## 公开成员

| 名称                                              | 类型 | 定义位置 |
| ------------------------------------------------- | ---- | -------- |
| [`State`](#state)                                 | 类   | 本页     |
| [`FlyRulerEnv`](#flyrulerenv)                     | 类   | 本页     |
| [`FlyRulerVectorizedEnv`](#flyrulervectorizedenv) | 类   | 本页     |
| [`NumpyEnv`](#numpyenv)                           | 类   | 本页     |
| [`TorchEnv`](#torchenv)                           | 类   | 本页     |
| [`TorchVectorizedEnv`](#torchvectorizedenv)       | 类   | 本页     |
| [`JaxEnv`](#jaxenv)                               | 类   | 本页     |
| [`JaxVectorizedEnv`](#jaxvectorizedenv)           | 类   | 本页     |
| [`CasADiEnv`](#casadienv)                         | 类   | 本页     |
| [`CasADiVectorizedEnv`](#casadivectorizedenv)     | 类   | 本页     |

## 定义

<a id="state"></a>

### `State`

```python
class State(step_count: ArrayT, t: ArrayT, x: ArrayT, xd: ArrayT, p: ArrayT, u: ArrayT, y: ArrayT, effects: ArrayT, custom_data: dict[str, ArrayT] | None = None)
```

一次环境采样对应的完整运行状态。

所有数组字段均使用同一种后端数组类型。State 在首次使用 JAX 环境时注册为 PyTree，因此可作为 `jax.jit`、`jax.vmap` 的输入和输出；标准 NumPy 环境不导入 JAX。`custom_data` 用于保存环境外部的附加数组状态。dataclass 冻结字段赋值，但不深度冻结数组或自定义数据字典，构造和 step 都保留这些对象引用。

**属性**

| 名称 | 类型 | 说明 |
| --- | --- | --- |
| <code>step_count</code> | <code>ArrayT</code> | 已完成的离散步数；向量环境共享一个标量计数。 |
| <code>t</code> | <code>ArrayT</code> | 当前仿真时间；向量环境共享一个标量时间。 |
| <code>x</code> | <code>ArrayT</code> | 连续状态，单环境形状为 <code>(n_x,)</code>，向量环境形状为 <code>(B, n_x)</code>。 |
| <code>xd</code> | <code>ArrayT</code> | 离散状态，单环境形状为 <code>(n_xd,)</code>，向量环境形状为 <code>(B, n_xd)</code>。 |
| <code>p</code> | <code>ArrayT</code> | 参数，单环境形状为 <code>(n_p,)</code>，向量环境形状为 <code>(B, n_p)</code>。 |
| <code>u</code> | <code>ArrayT</code> | 最近一次输入，单环境形状为 <code>(n_u,)</code>，向量环境形状为 <code>(B, n_u)</code>。 |
| <code>y</code> | <code>ArrayT</code> | 最近一次模型输出，单环境形状为 <code>(n_y,)</code>，向量环境形状为 <code>(B, n_y)</code>。 |
| <code>effects</code> | <code>ArrayT</code> | 最近一次模型效应，单环境形状为 <code>(n_e,)</code>，向量环境形状为 <code>(B, n_e)</code>。 |
| <code>custom_data</code> | <code>dict[str, ArrayT] \| None</code> | 可选的用户数组字典，reset 时设置并在每步原样保留。 |

<a id="state-step_count"></a>

#### `step_count`

```python
step_count: ArrayT
```

已完成的离散步数；向量环境共享该标量。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/env/base.py:67`

<a id="state-t"></a>

#### `t`

```python
t: ArrayT
```

当前仿真时间；向量环境共享该标量。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/env/base.py:69`

<a id="state-x"></a>

#### `x`

```python
x: ArrayT
```

连续状态向量，首轴仅在向量环境中表示环境批次。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/env/base.py:71`

<a id="state-xd"></a>

#### `xd`

```python
xd: ArrayT
```

离散状态向量，首轴仅在向量环境中表示环境批次。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/env/base.py:73`

<a id="state-p"></a>

#### `p`

```python
p: ArrayT
```

模型参数向量。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/env/base.py:75`

<a id="state-u"></a>

#### `u`

```python
u: ArrayT
```

最近一次传入的控制向量。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/env/base.py:77`

<a id="state-y"></a>

#### `y`

```python
y: ArrayT
```

最近一次模型计算的输出向量。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/env/base.py:79`

<a id="state-effects"></a>

#### `effects`

```python
effects: ArrayT
```

最近一次模型计算的效应向量。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/env/base.py:81`

<a id="state-custom_data"></a>

#### `custom_data`

```python
custom_data: dict[str, ArrayT] | None = None
```

可选的用户自定义数组状态；保留调用方提供的字典与数组对象。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/env/base.py:83`

<a id="state-tree_flatten"></a>

#### `tree_flatten`

```python
def tree_flatten() -> tuple[tuple[ArrayT, ArrayT, ArrayT, ArrayT, ArrayT, ArrayT, ArrayT, ArrayT, dict[str, ArrayT]], bool]
```

将 State 展平为有序 PyTree 子数组与静态结构标记。

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>tuple[ArrayT, ArrayT, ArrayT, ArrayT, ArrayT, ArrayT, ArrayT, ArrayT, dict[str, ArrayT]]</code> | <code>(children, has_custom_data)</code>。<code>children</code> 顺序固定为 |
| <code>bool</code> | <code>(step_count, t, x, xd, p, u, y, effects, custom_data)</code>；当 |
| <code>tuple[tuple[ArrayT, ArrayT, ArrayT, ArrayT, ArrayT, ArrayT, ArrayT, ArrayT, dict[str, ArrayT]], bool]</code> | <code>custom_data</code> 为 <code>None</code> 时，相应子树用空字典占位并将静态标记设为 |
| <code>tuple[tuple[ArrayT, ArrayT, ArrayT, ArrayT, ArrayT, ArrayT, ArrayT, ArrayT, dict[str, ArrayT]], bool]</code> | <code>False</code>。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/env/base.py:90`

<a id="state-tree_unflatten"></a>

#### `tree_unflatten`

```python
def tree_unflatten(has_custom_data: bool, children: tuple[ArrayT, ArrayT, ArrayT, ArrayT, ArrayT, ArrayT, ArrayT, ArrayT, dict[str, ArrayT]]) -> State[ArrayT]
```

按 `tree_flatten` 的顺序从子数组恢复 State。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>has_custom_data</code> | <code>bool</code> | <code>—</code> | 配对 flatten 的静态标记；为 <code>False</code> 时恢复为 <code>custom_data=None</code>。 |
| <code>children</code> | <code>tuple[ArrayT, ArrayT, ArrayT, ArrayT, ArrayT, ArrayT, ArrayT, ArrayT, dict[str, ArrayT]]</code> | <code>—</code> | 依次为 step_count、t、x、xd、p、u、y、effects 和 custom_data 的 PyTree 子数组。 |

**返回**

| 类型                       | 说明                                         |
| -------------------------- | -------------------------------------------- |
| <code>State[ArrayT]</code> | 具有原字段布局及自定义数据存在状态的 State。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/env/base.py:127`

<a id="state-__init__"></a>

#### `__init__`

```python
def __init__(step_count: ArrayT, t: ArrayT, x: ArrayT, xd: ArrayT, p: ArrayT, u: ArrayT, y: ArrayT, effects: ArrayT, custom_data: dict[str, ArrayT] | None = None) -> None
```

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/env/base.py`

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/env/base.py:46`

<a id="flyrulerenv"></a>

### `FlyRulerEnv`

```python
class FlyRulerEnv(runtime: EnvironmentRuntime[ArrayT], array_type: type[ArrayT])
```

基于已编译模型的单环境接口。

子类负责把具体模型或代码生成目标封装为内部运行时，并提供对应数组类型。 `reset` 的状态和离散状态缺省值来自编译模型；显式参数会分别覆盖对应默认值。

<a id="flyrulerenv-array_type"></a>

#### `array_type`

```python
array_type: type[ArrayT] = array_type
```

该环境公开状态字段所使用的数组类型。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/env/base.py:263`

<a id="flyrulerenv-__init__"></a>

#### `__init__`

```python
def __init__(runtime: EnvironmentRuntime[ArrayT], array_type: type[ArrayT])
```

创建标量环境。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>runtime</code> | <code>EnvironmentRuntime[ArrayT]</code> | <code>—</code> | 单模型后端函数及默认值；不得包含 batch 维。 |
| <code>array_type</code> | <code>type[ArrayT]</code> | <code>—</code> | 后端数组运行时类型，例如 <code>numpy.ndarray</code> 或 <code>jax.Array</code>。 |

**异常**

| 类型                    | 说明                                    |
| ----------------------- | --------------------------------------- |
| <code>ValueError</code> | <code>runtime</code> 是批量模型时抛出。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/env/base.py:250`

<a id="flyrulerenv-reset"></a>

#### `reset`

```python
def reset(*, x: ArrayT | None = None, xd: ArrayT | None = None, p: ArrayT | None = None, u: ArrayT | None = None, custom_data: dict[str, ArrayT] | None = None) -> State[ArrayT]
```

初始化环境状态并计算初始输出。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>ArrayT \| None</code> | <code>None</code> | 连续状态 <code>(n_x,)</code>；省略时用模型状态默认值。 |
| <code>xd</code> | <code>ArrayT \| None</code> | <code>None</code> | 离散状态 <code>(n_xd,)</code>；省略时用模型离散状态默认值。 |
| <code>p</code> | <code>ArrayT \| None</code> | <code>None</code> | 参数 <code>(n_p,)</code>；省略时用模型参数默认值。 |
| <code>u</code> | <code>ArrayT \| None</code> | <code>None</code> | 初始输入 <code>(n_u,)</code>；省略时为零向量。 |
| <code>custom_data</code> | <code>dict[str, ArrayT] \| None</code> | <code>None</code> | 用户附加数组字典，之后由 <code>step</code> 原样保留。 |

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>State[ArrayT]</code> | <code>step_count=0</code>、<code>t=0</code> 且含初始输出/效应的 State。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/env/base.py:265`

<a id="flyrulerenv-step"></a>

#### `step`

```python
def step(state: State[ArrayT], u: ArrayT) -> tuple[State[ArrayT], dict[str, ArrayT]]
```

推进一个离散步并返回新状态和效应信息。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>state</code> | <code>State[ArrayT]</code> | <code>—</code> | 当前环境状态。 |
| <code>u</code> | <code>ArrayT</code> | <code>—</code> | 本步输入向量 <code>(n_u,)</code>。 |

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>State[ArrayT]</code> | 新 State 与包含 <code>effects</code> 的信息字典。输出和效应遵循模型 |
| <code>dict[str, ArrayT]</code> | <code>discrete_fn</code> 的一步时序。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/env/base.py:313`

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/env/base.py:240`

<a id="flyrulervectorizedenv"></a>

### `FlyRulerVectorizedEnv`

```python
class FlyRulerVectorizedEnv(runtime: EnvironmentRuntime[ArrayT], num_envs: int, array_type: type[ArrayT])
```

支持定长批次的向量环境接口。

<a id="flyrulervectorizedenv-array_type"></a>

#### `array_type`

```python
array_type: type[ArrayT] = array_type
```

该环境公开状态字段所使用的数组类型。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/env/base.py:373`

<a id="flyrulervectorizedenv-__init__"></a>

#### `__init__`

```python
def __init__(runtime: EnvironmentRuntime[ArrayT], num_envs: int, array_type: type[ArrayT])
```

创建具有固定环境数量的向量环境。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>runtime</code> | <code>EnvironmentRuntime[ArrayT]</code> | <code>—</code> | 与 <code>num_envs</code> 同批次大小的运行时。 |
| <code>num_envs</code> | <code>int</code> | <code>—</code> | 环境数量；必须大于零，批大小为一仍保留二维数组形状。 |
| <code>array_type</code> | <code>type[ArrayT]</code> | <code>—</code> | 后端数组运行时类型。 |

**异常**

| 类型                    | 说明                                     |
| ----------------------- | ---------------------------------------- |
| <code>ValueError</code> | 环境数量无效或与运行时批次不一致时抛出。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/env/base.py:348`

<a id="flyrulervectorizedenv-reset"></a>

#### `reset`

```python
def reset(*, x: ArrayT | None = None, xd: ArrayT | None = None, p: ArrayT | None = None, u: ArrayT | None = None, custom_data: dict[str, ArrayT] | None = None) -> State[ArrayT]
```

初始化批量环境并计算各样本的初始输出。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>ArrayT \| None</code> | <code>None</code> | 连续状态 <code>(B, n_x)</code>；省略时使用已按样本重复的默认值。 |
| <code>xd</code> | <code>ArrayT \| None</code> | <code>None</code> | 离散状态 <code>(B, n_xd)</code>；省略时使用已按样本重复的默认值。 |
| <code>p</code> | <code>ArrayT \| None</code> | <code>None</code> | 参数 <code>(B, n_p)</code>；省略时使用已按样本重复的模型默认值。 |
| <code>u</code> | <code>ArrayT \| None</code> | <code>None</code> | 初始输入 <code>(B, n_u)</code>；省略时为零矩阵，显式值必须带完整批次维。 |
| <code>custom_data</code> | <code>dict[str, ArrayT] \| None</code> | <code>None</code> | 用户附加数组字典，之后由 <code>step</code> 原样保留。 |

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>State[ArrayT]</code> | 共享标量时间/步数、批量模型向量和初始输出组成的 State。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/env/base.py:375`

<a id="flyrulervectorizedenv-step"></a>

#### `step`

```python
def step(state: State[ArrayT], u: ArrayT) -> tuple[State[ArrayT], dict[str, ArrayT]]
```

同时推进各环境一个离散步。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>state</code> | <code>State[ArrayT]</code> | <code>—</code> | 当前批量环境状态。 |
| <code>u</code> | <code>ArrayT</code> | <code>—</code> | 本步输入 <code>(B, n_u)</code>，每行对应一个环境。 |

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>State[ArrayT]</code> | 新 State 与包含批量 <code>effects</code> 的信息字典；<code>t</code> 和 <code>step_count</code> |
| <code>dict[str, ArrayT]</code> | 仍是共享标量。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/env/base.py:424`

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/env/base.py:342`

<a id="numpyenv"></a>

### `NumpyEnv`

```python
class NumpyEnv(model: CompiledModel[NumpyArray])
```

在 NumPy 后端上执行单个已编译模型环境。

`reset` 使用模型状态声明的默认初值，未配置的状态由模型变量视图补零；每步通过模型的离散函数推进状态。该入口不导入或要求安装 JAX。

<a id="numpyenv-__init__"></a>

#### `__init__`

```python
def __init__(model: CompiledModel[NumpyArray])
```

封装 NumPy 编译模型。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>model</code> | <code>CompiledModel[NumpyArray]</code> | <code>—</code> | 以 <code>fr.targets.numpy</code> 编译的模型。 |

**异常**

| 类型                   | 说明                                         |
| ---------------------- | -------------------------------------------- |
| <code>TypeError</code> | 模型 backend 不是标准 NumPy backend 时抛出。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/env/numpy.py:19`

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/env/numpy.py:12`

<a id="torchenv"></a>

### `TorchEnv`

```python
class TorchEnv(model: TorchModel)
```

直接执行 PyTorch 模型，连续多步保持自动微分依赖。

<a id="torchenv-__init__"></a>

#### `__init__`

```python
def __init__(model: TorchModel)
```

封装已配置设备和精度的标量模型。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>model</code> | <code>TorchModel</code> | <code>—</code> | 使用 <code>TorchTarget</code> 编译的模型。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/env/torch.py:18`

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/env/torch.py:15`

<a id="torchvectorizedenv"></a>

### `TorchVectorizedEnv`

```python
class TorchVectorizedEnv(model: TorchModel, num_envs: int)
```

共用固定批大小视图的 PyTorch 向量环境。

<a id="torchvectorizedenv-__init__"></a>

#### `__init__`

```python
def __init__(model: TorchModel, num_envs: int)
```

创建模型的轻量批量视图并封装为环境。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>model</code> | <code>TorchModel</code> | <code>—</code> | 使用 <code>TorchTarget</code> 编译的标量模型。 |
| <code>num_envs</code> | <code>int</code> | <code>—</code> | 并行环境数量，必须大于零。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/env/torch.py:33`

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/env/torch.py:30`

<a id="jaxenv"></a>

### `JaxEnv`

```python
class JaxEnv(model: CompiledModel[JaxArray])
```

在 JAX backend 上执行单个模型环境，并注册 State PyTree。

<a id="jaxenv-__init__"></a>

#### `__init__`

```python
def __init__(model: CompiledModel[JaxArray])
```

封装 JAX 编译模型。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>model</code> | <code>CompiledModel[JaxArray]</code> | <code>—</code> | 以 <code>fr.targets.jax</code> 编译的模型。 |

**异常**

| 类型 | 说明 |
| --- | --- |
| <code>ImportError</code> | 未安装 JAX 时提示安装 <code>fly-ruler[jax]</code>。 |
| <code>TypeError</code> | 模型 backend 不是 JAX backend 时抛出。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/env/jax.py:20`

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/env/jax.py:17`

<a id="jaxvectorizedenv"></a>

### `JaxVectorizedEnv`

```python
class JaxVectorizedEnv(model: CompiledModel[JaxArray], num_envs: int)
```

使用 `jax.vmap` 并行执行固定数量的 JAX 环境。

<a id="jaxvectorizedenv-__init__"></a>

#### `__init__`

```python
def __init__(model: CompiledModel[JaxArray], num_envs: int)
```

封装 JAX 模型并按 `num_envs` 向量化函数。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>model</code> | <code>CompiledModel[JaxArray]</code> | <code>—</code> | 以 <code>fr.targets.jax</code> 编译的单环境模型。 |
| <code>num_envs</code> | <code>int</code> | <code>—</code> | 并行环境数，必须大于零；值一仍使用批量二维布局。 |

**异常**

| 类型 | 说明 |
| --- | --- |
| <code>ImportError</code> | 未安装 JAX 时提示安装 <code>fly-ruler[jax]</code>。 |
| <code>TypeError</code> | 模型 backend 不是 JAX backend 时抛出。 |
| <code>ValueError</code> | <code>num_envs</code> 无效时抛出。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/env/jax.py:49`

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/env/jax.py:46`

<a id="casadienv"></a>

### `CasADiEnv`

```python
class CasADiEnv(model: CasadiModel, target: NativeTarget | None = None, compiler: Compiler | None = None)
```

将 CasADi 模型转换为 native NumPy 单环境执行。

<a id="casadienv-__init__"></a>

#### `__init__`

```python
def __init__(model: CasadiModel, target: NativeTarget | None = None, compiler: Compiler | None = None)
```

转换 CasADi 模型并创建 native 环境。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>model</code> | <code>CasadiModel</code> | <code>—</code> | 以 CasADi backend 编译的模型。 |
| <code>target</code> | <code>NativeTarget \| None</code> | <code>None</code> | 可选 native 编译目标；省略时使用默认 <code>NativeTarget()</code>。 |
| <code>compiler</code> | <code>Compiler \| None</code> | <code>None</code> | 可选转换编译器；省略时创建默认 <code>Compiler()</code>。 |

**异常**

| 类型                      | 说明                                      |
| ------------------------- | ----------------------------------------- |
| <code>TypeError</code>    | 模型 backend 不是 CasADi backend 时抛出。 |
| <code>RuntimeError</code> | native 构建失败时由 core 编译器抛出。     |

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/env/casadi.py:22`

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/env/casadi.py:19`

<a id="casadivectorizedenv"></a>

### `CasADiVectorizedEnv`

```python
class CasADiVectorizedEnv(model: CasadiModel, num_envs: int, target: NativeBatchTarget | None = None, compiler: Compiler | None = None)
```

将 CasADi 模型转换为 native batch NumPy 向量环境。

<a id="casadivectorizedenv-__init__"></a>

#### `__init__`

```python
def __init__(model: CasadiModel, num_envs: int, target: NativeBatchTarget | None = None, compiler: Compiler | None = None)
```

转换 CasADi 模型并创建固定批次的 native 环境。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>model</code> | <code>CasadiModel</code> | <code>—</code> | 以 CasADi backend 编译的模型。 |
| <code>num_envs</code> | <code>int</code> | <code>—</code> | 批量环境数；B=1 仍使用 <code>(1, n)</code> 输入/状态布局。 |
| <code>target</code> | <code>NativeBatchTarget \| None</code> | <code>None</code> | 可选 native batch 目标，批次大小须与 <code>num_envs</code> 相等； 省略时创建对应大小的 <code>NativeBatchTarget</code>。 |
| <code>compiler</code> | <code>Compiler \| None</code> | <code>None</code> | 可选转换编译器；省略时创建默认 <code>Compiler()</code>。 |

**异常**

| 类型                      | 说明                                            |
| ------------------------- | ----------------------------------------------- |
| <code>TypeError</code>    | 模型 backend 不是 CasADi backend 时抛出。       |
| <code>ValueError</code>   | 目标批次与 <code>num_envs</code> 不一致时抛出。 |
| <code>RuntimeError</code> | native batch 构建失败时由 core 编译器抛出。     |

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/env/casadi.py:57`

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/env/casadi.py:54`
