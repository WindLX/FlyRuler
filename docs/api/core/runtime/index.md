# fly_ruler_core.runtime

> 本页由 `fr-docs gen-api` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

fly_ruler_core 的运行时公开入口。

导出已编译模型的向量视图（`CompiledModel`、`VariableView`、`VariableInfo`）以及后端数组与取值类型别名，供模型代码在不接触编译计划细节的情况下读写扁平 ABI 向量。

## 公开成员

| 名称 | 类型 | 定义位置 |
| --- | --- | --- |
| [`NumpyArray`](#numpyarray) | 类型别名 | 本页 |
| [`JaxArray`](#jaxarray) | 类型别名 | 本页 |
| [`CasadiArray`](#casadiarray) | 类型别名 | 本页 |
| [`CasadiDMArray`](#casadidmarray) | 类型别名 | 本页 |
| [`CasadiSXArray`](#casadisxarray) | 类型别名 | 本页 |
| [`CasadiMXArray`](#casadimxarray) | 类型别名 | 本页 |
| [`BuildValue`](#buildvalue) | 类型别名 | 本页 |
| [`RuntimeInput`](#runtimeinput) | 类型别名 | 本页 |
| [`CompiledModel`](#compiledmodel) | 类 | 本页 |
| [`NativeModel`](#nativemodel) | 类 | 本页 |
| [`BatchModel`](#batchmodel) | 类 | 本页 |
| [`BatchVariableView`](#batchvariableview) | 类 | 本页 |
| [`CasadiModel`](#casadimodel) | 类 | 本页 |
| [`CasadiFunctionView`](#casadifunctionview) | 类 | 本页 |
| [`RuntimeFunctions`](#runtimefunctions) | 类 | 本页 |
| [`StepFn`](#stepfn) | 类 | 本页 |
| [`DiscreteFn`](#discretefn) | 类 | 本页 |
| [`ConstrainFn`](#constrainfn) | 类 | 本页 |
| [`DefaultPFn`](#defaultpfn) | 类 | 本页 |
| [`ContinuousResult`](#continuousresult) | 类 | 本页 |
| [`DiscreteResult`](#discreteresult) | 类 | 本页 |
| [`CasadiFunctionSet`](#casadifunctionset) | 类 | 本页 |
| [`ModelDescription`](#modeldescription) | 类 | 本页 |
| [`ModelInspection`](#modelinspection) | 类 | 本页 |
| [`VariableSpaceDescription`](#variablespacedescription) | 类 | 本页 |
| [`StatePairInfo`](#statepairinfo) | 类 | 本页 |
| [`TargetKind`](#targetkind) | 类 | 本页 |
| [`TargetProvenance`](#targetprovenance) | 类 | 本页 |
| [`NumericalSettings`](#numericalsettings) | 类 | 本页 |
| [`VariableInfo`](#variableinfo) | 类 | 本页 |
| [`VariableView`](#variableview) | 类 | 本页 |

## 定义

<a id="numpyarray"></a>

### `NumpyArray`

```python
type NumpyArray = NDArray[np.float64]
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/backend.py:24`

<a id="jaxarray"></a>

### `JaxArray`

```python
type JaxArray = Any
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/backend.py:46`

<a id="casadiarray"></a>

### `CasadiArray`

```python
type CasadiArray = Any
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/backend.py:47`

<a id="casadidmarray"></a>

### `CasadiDMArray`

```python
type CasadiDMArray = Any
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/backend.py:48`

<a id="casadisxarray"></a>

### `CasadiSXArray`

```python
type CasadiSXArray = Any
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/backend.py:49`

<a id="casadimxarray"></a>

### `CasadiMXArray`

```python
type CasadiMXArray = Any
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/backend.py:50`

<a id="buildvalue"></a>

### `BuildValue`

```python
type BuildValue = ArrayT | ArrayLike
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/backend.py:32`

<a id="runtimeinput"></a>

### `RuntimeInput`

```python
type RuntimeInput = ArrayT | NumpyArray
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/backend.py:33`

<a id="compiledmodel"></a>

### `CompiledModel`

```python
class CompiledModel(functions: RuntimeFunctions[ArrayT], description: ModelDescription, inspect: ModelInspection, provenance: TargetProvenance, settings: NumericalSettings, backend: Backend[ArrayT], artifact: Artifact | None = None, compilation_report: CompilationReport | None = None)
```

某个编译后端的可执行函数，以及覆盖全部扁平 ABI 向量的路径视图。

初始化时参数 payload 引用被解析一次并作为 `p` 的默认值。`x/xd/u/p.build` 把命名值转换为后端原生的扁平向量，`x/xd/y/effects.read` 执行反向映射；生成的数值函数本身只接受扁平向量。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>module</code> | — | <code>—</code> | 生成模块，持有连续与可选的离散、约束函数。 |
| <code>plan</code> | — | <code>—</code> | Rust 编译计划，定义各变量空间的路径、切片与执行顺序。 |
| <code>backend</code> | <code>Backend[ArrayT]</code> | <code>—</code> | 负责数组构造与宿主转换的后端实现。 |
| <code>dt</code> | — | <code>—</code> | 离散步长，单位为秒，<code>0.0</code> 表示未声明。 |
| <code>artifact</code> | <code>Artifact \| None</code> | <code>None</code> | 编译产物的来源信息，没有持久化产物时为 <code>None</code>。 |
| <code>compilation_report</code> | <code>CompilationReport \| None</code> | <code>None</code> | 编译过程报告，未收集时为 <code>None</code>。 |

<a id="compiledmodel-functions"></a>

#### `functions`

```python
functions: RuntimeFunctions[ArrayT]
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:174`

<a id="compiledmodel-description"></a>

#### `description`

```python
description: ModelDescription
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:176`

<a id="compiledmodel-inspect"></a>

#### `inspect`

```python
inspect: ModelInspection
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:178`

<a id="compiledmodel-provenance"></a>

#### `provenance`

```python
provenance: TargetProvenance
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:180`

<a id="compiledmodel-settings"></a>

#### `settings`

```python
settings: NumericalSettings
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:182`

<a id="compiledmodel-backend"></a>

#### `backend`

```python
backend: Backend[ArrayT]
```

负责数组构造、扁平化与宿主转换的后端实现。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:184`

<a id="compiledmodel-artifact"></a>

#### `artifact`

```python
artifact: Artifact | None = None
```

编译产物的来源信息，没有持久化产物时为 `None`。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:187`

<a id="compiledmodel-compilation_report"></a>

#### `compilation_report`

```python
compilation_report: CompilationReport | None = None
```

编译过程报告，未收集时为 `None`。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:190`

<a id="compiledmodel-x"></a>

#### `x`

```python
x: VariableView[ArrayT] = field(init=False)
```

状态空间视图，按计划顺序暴露全部状态切片。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:193`

<a id="compiledmodel-xdot"></a>

#### `xdot`

```python
xdot: VariableView[ArrayT] = field(init=False)
```

状态导数空间视图，坐标由动力学声明而非由 `x` 长度推断。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:196`

<a id="compiledmodel-xd"></a>

#### `xd`

```python
xd: VariableView[ArrayT] = field(init=False)
```

离散状态空间视图，用于逐步更新的状态量。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:199`

<a id="compiledmodel-u"></a>

#### `u`

```python
u: VariableView[ArrayT] = field(init=False)
```

输入空间视图，覆盖全部外部输入切片。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:202`

<a id="compiledmodel-p"></a>

#### `p`

```python
p: VariableView[ArrayT] = field(init=False)
```

参数空间视图，缺失取值由 `param_defaults` 提供默认值。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:205`

<a id="compiledmodel-y"></a>

#### `y`

```python
y: VariableView[ArrayT] = field(init=False)
```

输出空间视图，只读，不参与 `build` 打包。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:208`

<a id="compiledmodel-effects"></a>

#### `effects`

```python
effects: VariableView[ArrayT] = field(init=False)
```

效应空间视图，只读，汇总非状态、非输出的副作用量。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:211`

<a id="compiledmodel-continuous_fn"></a>

#### `continuous_fn`

```python
continuous_fn: StepFn[ArrayT]
```

连续动力学与输出函数，签名为 `(t0, x0, xd0, u, p)`。

**返回**

| 类型                        | 说明                     |
| --------------------------- | ------------------------ |
| <code>StepFn[ArrayT]</code> | 生成模块暴露的连续函数。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:241`

<a id="compiledmodel-discrete_fn"></a>

#### `discrete_fn`

```python
discrete_fn: DiscreteFn[ArrayT]
```

内联积分器的一步更新函数。

**返回**

| 类型                            | 说明                     |
| ------------------------------- | ------------------------ |
| <code>DiscreteFn[ArrayT]</code> | 生成模块暴露的离散函数。 |

**异常**

| 类型                      | 说明                           |
| ------------------------- | ------------------------------ |
| <code>RuntimeError</code> | 当生成模块没有离散函数时抛出。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:250`

<a id="compiledmodel-constrain_fn"></a>

#### `constrain_fn`

```python
constrain_fn: ConstrainFn[ArrayT]
```

状态约束函数，把状态投影回声明的约束集合。

**返回**

| 类型                             | 说明                     |
| -------------------------------- | ------------------------ |
| <code>ConstrainFn[ArrayT]</code> | 生成模块暴露的约束函数。 |

**异常**

| 类型                      | 说明                           |
| ------------------------- | ------------------------------ |
| <code>RuntimeError</code> | 当生成模块没有约束函数时抛出。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:264`

<a id="compiledmodel-n_x"></a>

#### `n_x`

```python
n_x: int
```

状态向量的标量总数。

**返回**

| 类型             | 说明       |
| ---------------- | ---------- |
| <code>int</code> | 状态维度。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:278`

<a id="compiledmodel-n_xdot"></a>

#### `n_xdot`

```python
n_xdot: int
```

状态导数向量的标量总数。

**返回**

| 类型             | 说明           |
| ---------------- | -------------- |
| <code>int</code> | 状态导数维度。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:287`

<a id="compiledmodel-n_xd"></a>

#### `n_xd`

```python
n_xd: int
```

离散状态向量的标量总数。

**返回**

| 类型             | 说明           |
| ---------------- | -------------- |
| <code>int</code> | 离散状态维度。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:296`

<a id="compiledmodel-n_p"></a>

#### `n_p`

```python
n_p: int
```

参数向量的标量总数。

**返回**

| 类型             | 说明       |
| ---------------- | ---------- |
| <code>int</code> | 参数维度。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:305`

<a id="compiledmodel-n_u"></a>

#### `n_u`

```python
n_u: int
```

输入向量的标量总数。

**返回**

| 类型             | 说明       |
| ---------------- | ---------- |
| <code>int</code> | 输入维度。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:314`

<a id="compiledmodel-n_y"></a>

#### `n_y`

```python
n_y: int
```

输出向量的标量总数。

**返回**

| 类型             | 说明       |
| ---------------- | ---------- |
| <code>int</code> | 输出维度。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:323`

<a id="compiledmodel-n_e"></a>

#### `n_e`

```python
n_e: int
```

效应向量的标量总数。

**返回**

| 类型             | 说明       |
| ---------------- | ---------- |
| <code>int</code> | 效应维度。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:332`

<a id="compiledmodel-state_pairs"></a>

#### `state_pairs`

```python
state_pairs: tuple[StatePairInfo, ...]
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:341`

<a id="compiledmodel-param_defaults"></a>

#### `param_defaults`

```python
param_defaults: dict[str, object]
```

解析后的参数默认值。

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>dict[str, object]</code> | 完整参数路径到默认值的字典，payload 引用已解析为具体对象。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:345`

<a id="compiledmodel-dt"></a>

#### `dt`

```python
dt: float
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:362`

<a id="compiledmodel-to_numpy"></a>

#### `to_numpy`

```python
def to_numpy(value: BuildValue[ArrayT], *, copy: bool = True) -> NumpyArray
```

把后端值转换为可预期的宿主 NumPy 数组。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>value</code> | <code>BuildValue[ArrayT]</code> | <code>—</code> | 待转换的后端值或宿主值。 |
| <code>copy</code> | <code>bool</code> | <code>True</code> | 是否强制复制，默认为 <code>True</code>。 |

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>NumpyArray</code> | 类型为 <code>float64</code>、按 C 顺序存储的 NumPy 数组。 |

> [!NOTE]
>
> 默认 `copy=True` 时结果总是可写；`copy=False` 可能返回只读或由后端持有的视图，只适合立即检查。含自由变量的符号 CasADi 值必须先求值才能跨越这条数值宿主边界。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:365`

<a id="compiledmodel-dump"></a>

#### `dump`

```python
def dump() -> dict[str, object]
```

返回模型的可序列化摘要。

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>dict[str, object]</code> | 含后端名、步长、各空间维度、执行顺序与 artifact 键的字典。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:415`

<a id="compiledmodel-__init__"></a>

#### `__init__`

```python
def __init__(functions: RuntimeFunctions[ArrayT], description: ModelDescription, inspect: ModelInspection, provenance: TargetProvenance, settings: NumericalSettings, backend: Backend[ArrayT], artifact: Artifact | None = None, compilation_report: CompilationReport | None = None) -> None
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py`

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:157`

<a id="nativemodel"></a>

### `NativeModel`

```python
class NativeModel(functions: RuntimeFunctions[ArrayT], description: ModelDescription, inspect: ModelInspection, provenance: TargetProvenance, settings: NumericalSettings, backend: Backend[ArrayT], artifact: Artifact | None = None, compilation_report: CompilationReport | None = None, _runtime_owner: TemporaryDirectory[str] | None = None)
```

<a id="nativemodel-__init__"></a>

#### `__init__`

```python
def __init__(functions: RuntimeFunctions[ArrayT], description: ModelDescription, inspect: ModelInspection, provenance: TargetProvenance, settings: NumericalSettings, backend: Backend[ArrayT], artifact: Artifact | None = None, compilation_report: CompilationReport | None = None, _runtime_owner: TemporaryDirectory[str] | None = None) -> None
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py`

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:434`

<a id="batchmodel"></a>

### `BatchModel`

```python
class BatchModel(functions: RuntimeFunctions[NumpyArray], description: ModelDescription, inspect: ModelInspection, provenance: TargetProvenance, settings: NumericalSettings, backend: Backend[NumpyArray], batch_size: int, artifact: Artifact | None = None, compilation_report: CompilationReport | None = None, _runtime_owner: TemporaryDirectory[str] | None = None)
```

<a id="batchmodel-functions"></a>

#### `functions`

```python
functions: RuntimeFunctions[NumpyArray]
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/batch.py:241`

<a id="batchmodel-description"></a>

#### `description`

```python
description: ModelDescription
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/batch.py:242`

<a id="batchmodel-inspect"></a>

#### `inspect`

```python
inspect: ModelInspection
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/batch.py:243`

<a id="batchmodel-provenance"></a>

#### `provenance`

```python
provenance: TargetProvenance
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/batch.py:244`

<a id="batchmodel-settings"></a>

#### `settings`

```python
settings: NumericalSettings
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/batch.py:245`

<a id="batchmodel-backend"></a>

#### `backend`

```python
backend: Backend[NumpyArray]
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/batch.py:246`

<a id="batchmodel-batch_size"></a>

#### `batch_size`

```python
batch_size: int
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/batch.py:247`

<a id="batchmodel-artifact"></a>

#### `artifact`

```python
artifact: Artifact | None = None
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/batch.py:248`

<a id="batchmodel-compilation_report"></a>

#### `compilation_report`

```python
compilation_report: CompilationReport | None = None
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/batch.py:249`

<a id="batchmodel-x"></a>

#### `x`

```python
x: BatchVariableView = field(init=False)
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/batch.py:251`

<a id="batchmodel-xdot"></a>

#### `xdot`

```python
xdot: BatchVariableView = field(init=False)
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/batch.py:252`

<a id="batchmodel-xd"></a>

#### `xd`

```python
xd: BatchVariableView = field(init=False)
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/batch.py:253`

<a id="batchmodel-u"></a>

#### `u`

```python
u: BatchVariableView = field(init=False)
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/batch.py:254`

<a id="batchmodel-p"></a>

#### `p`

```python
p: BatchVariableView = field(init=False)
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/batch.py:255`

<a id="batchmodel-y"></a>

#### `y`

```python
y: BatchVariableView = field(init=False)
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/batch.py:256`

<a id="batchmodel-effects"></a>

#### `effects`

```python
effects: BatchVariableView = field(init=False)
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/batch.py:257`

<a id="batchmodel-dt"></a>

#### `dt`

```python
dt: float
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/batch.py:291`

<a id="batchmodel-state_pairs"></a>

#### `state_pairs`

```python
state_pairs: tuple[StatePairInfo, ...]
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/batch.py:295`

<a id="batchmodel-n_x"></a>

#### `n_x`

```python
n_x: int
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/batch.py:299`

<a id="batchmodel-n_xdot"></a>

#### `n_xdot`

```python
n_xdot: int
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/batch.py:303`

<a id="batchmodel-n_xd"></a>

#### `n_xd`

```python
n_xd: int
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/batch.py:307`

<a id="batchmodel-n_u"></a>

#### `n_u`

```python
n_u: int
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/batch.py:311`

<a id="batchmodel-n_p"></a>

#### `n_p`

```python
n_p: int
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/batch.py:315`

<a id="batchmodel-n_y"></a>

#### `n_y`

```python
n_y: int
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/batch.py:319`

<a id="batchmodel-n_e"></a>

#### `n_e`

```python
n_e: int
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/batch.py:323`

<a id="batchmodel-continuous_fn"></a>

#### `continuous_fn`

```python
continuous_fn: StepFn[NumpyArray]
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/batch.py:327`

<a id="batchmodel-discrete_fn"></a>

#### `discrete_fn`

```python
discrete_fn: DiscreteFn[NumpyArray]
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/batch.py:335`

<a id="batchmodel-constrain_fn"></a>

#### `constrain_fn`

```python
constrain_fn: ConstrainFn[NumpyArray]
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/batch.py:346`

<a id="batchmodel-__init__"></a>

#### `__init__`

```python
def __init__(functions: RuntimeFunctions[NumpyArray], description: ModelDescription, inspect: ModelInspection, provenance: TargetProvenance, settings: NumericalSettings, backend: Backend[NumpyArray], batch_size: int, artifact: Artifact | None = None, compilation_report: CompilationReport | None = None, _runtime_owner: TemporaryDirectory[str] | None = None) -> None
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/batch.py`

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/batch.py:239`

<a id="batchvariableview"></a>

### `BatchVariableView`

```python
class BatchVariableView(infos: tuple[VariableInfo, ...], total_size: int, batch_size: int, kind: str, _defaults: NumpyArray | None = None)
```

**运算符**

| 运算符          | 方法                     | 说明 |
| --------------- | ------------------------ | ---- |
| <code>[]</code> | <code>**getitem**</code> | —    |

<a id="batchvariableview-infos"></a>

#### `infos`

```python
infos: tuple[VariableInfo, ...]
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/batch.py:38`

<a id="batchvariableview-total_size"></a>

#### `total_size`

```python
total_size: int
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/batch.py:39`

<a id="batchvariableview-batch_size"></a>

#### `batch_size`

```python
batch_size: int
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/batch.py:40`

<a id="batchvariableview-kind"></a>

#### `kind`

```python
kind: str
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/batch.py:41`

<a id="batchvariableview-keys"></a>

#### `keys`

```python
keys: tuple[str, ...]
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/batch.py:51`

<a id="batchvariableview-names"></a>

#### `names`

```python
names: tuple[str, ...]
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/batch.py:55`

<a id="batchvariableview-info"></a>

#### `info`

```python
def info(key_or_name: str) -> VariableInfo
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/batch.py:58`

<a id="batchvariableview-slice_for"></a>

#### `slice_for`

```python
def slice_for(key_or_name: str) -> slice
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/batch.py:69`

<a id="batchvariableview-build"></a>

#### `build`

```python
def build(values: Mapping[BatchKey, BatchValue] | None = None) -> NumpyArray
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/batch.py:72`

<a id="batchvariableview-read"></a>

#### `read`

```python
def read(flat: BatchValue, *, by: str = 'name') -> dict[str, NumpyArray]
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/batch.py:115`

<a id="batchvariableview-default"></a>

#### `default`

```python
def default() -> NumpyArray
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/batch.py:133`

<a id="batchvariableview-__init__"></a>

#### `__init__`

```python
def __init__(infos: tuple[VariableInfo, ...], total_size: int, batch_size: int, kind: str, _defaults: NumpyArray | None = None) -> None
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/batch.py`

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/batch.py:36`

<a id="casadimodel"></a>

### `CasadiModel`

```python
class CasadiModel(functions: RuntimeFunctions[ArrayT], description: ModelDescription, inspect: ModelInspection, provenance: TargetProvenance, settings: NumericalSettings, backend: Backend[ArrayT], artifact: Artifact | None = None, compilation_report: CompilationReport | None = None, *, function_set: CasadiFunctionSet)
```

<a id="casadimodel-function_set"></a>

#### `function_set`

```python
function_set: CasadiFunctionSet = field(kw_only=True)
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:507`

<a id="casadimodel-sx"></a>

#### `sx`

```python
sx: CasadiFunctionView[CasadiSXArray]
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:522`

<a id="casadimodel-mx"></a>

#### `mx`

```python
mx: CasadiFunctionView[CasadiMXArray]
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:528`

<a id="casadimodel-__init__"></a>

#### `__init__`

```python
def __init__(functions: RuntimeFunctions[ArrayT], description: ModelDescription, inspect: ModelInspection, provenance: TargetProvenance, settings: NumericalSettings, backend: Backend[ArrayT], artifact: Artifact | None = None, compilation_report: CompilationReport | None = None, *, function_set: CasadiFunctionSet) -> None
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py`

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:505`

<a id="casadifunctionview"></a>

### `CasadiFunctionView`

```python
class CasadiFunctionView(functions: RuntimeFunctions[ArrayT], description: ModelDescription, runtime: type[RuntimeOps[ArrayT]])
```

<a id="casadifunctionview-functions"></a>

#### `functions`

```python
functions: RuntimeFunctions[ArrayT]
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:451`

<a id="casadifunctionview-description"></a>

#### `description`

```python
description: ModelDescription
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:452`

<a id="casadifunctionview-runtime"></a>

#### `runtime`

```python
runtime: type[RuntimeOps[ArrayT]]
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:453`

<a id="casadifunctionview-x"></a>

#### `x`

```python
x: VariableView[ArrayT] = field(init=False)
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:454`

<a id="casadifunctionview-xdot"></a>

#### `xdot`

```python
xdot: VariableView[ArrayT] = field(init=False)
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:455`

<a id="casadifunctionview-xd"></a>

#### `xd`

```python
xd: VariableView[ArrayT] = field(init=False)
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:456`

<a id="casadifunctionview-u"></a>

#### `u`

```python
u: VariableView[ArrayT] = field(init=False)
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:457`

<a id="casadifunctionview-p"></a>

#### `p`

```python
p: VariableView[ArrayT] = field(init=False)
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:458`

<a id="casadifunctionview-y"></a>

#### `y`

```python
y: VariableView[ArrayT] = field(init=False)
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:459`

<a id="casadifunctionview-effects"></a>

#### `effects`

```python
effects: VariableView[ArrayT] = field(init=False)
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:460`

<a id="casadifunctionview-continuous_fn"></a>

#### `continuous_fn`

```python
continuous_fn: StepFn[ArrayT]
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:489`

<a id="casadifunctionview-discrete_fn"></a>

#### `discrete_fn`

```python
discrete_fn: DiscreteFn[ArrayT] | None
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:493`

<a id="casadifunctionview-constrain_fn"></a>

#### `constrain_fn`

```python
constrain_fn: ConstrainFn[ArrayT] | None
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:497`

<a id="casadifunctionview-state_pairs"></a>

#### `state_pairs`

```python
state_pairs: tuple[StatePairInfo, ...]
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:501`

<a id="casadifunctionview-__init__"></a>

#### `__init__`

```python
def __init__(functions: RuntimeFunctions[ArrayT], description: ModelDescription, runtime: type[RuntimeOps[ArrayT]]) -> None
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py`

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:449`

<a id="runtimefunctions"></a>

### `RuntimeFunctions`

```python
class RuntimeFunctions(continuous_fn: StepFn[ArrayT], discrete_fn: DiscreteFn[ArrayT] | None = None, constrain_fn: ConstrainFn[ArrayT] | None = None, default_p_fn: DefaultPFn[ArrayT] | None = None)
```

<a id="runtimefunctions-continuous_fn"></a>

#### `continuous_fn`

```python
continuous_fn: StepFn[ArrayT]
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/functions.py:68`

<a id="runtimefunctions-discrete_fn"></a>

#### `discrete_fn`

```python
discrete_fn: DiscreteFn[ArrayT] | None = None
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/functions.py:69`

<a id="runtimefunctions-constrain_fn"></a>

#### `constrain_fn`

```python
constrain_fn: ConstrainFn[ArrayT] | None = None
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/functions.py:70`

<a id="runtimefunctions-default_p_fn"></a>

#### `default_p_fn`

```python
default_p_fn: DefaultPFn[ArrayT] | None = None
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/functions.py:71`

<a id="runtimefunctions-__init__"></a>

#### `__init__`

```python
def __init__(continuous_fn: StepFn[ArrayT], discrete_fn: DiscreteFn[ArrayT] | None = None, constrain_fn: ConstrainFn[ArrayT] | None = None, default_p_fn: DefaultPFn[ArrayT] | None = None) -> None
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/functions.py`

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/functions.py:66`

<a id="stepfn"></a>

### `StepFn`

```python
class StepFn(Protocol[ArrayT])
```

**运算符**

| 运算符          | 方法                  | 说明 |
| --------------- | --------------------- | ---- |
| <code>()</code> | <code>**call**</code> | —    |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/functions.py:29`

<a id="discretefn"></a>

### `DiscreteFn`

```python
class DiscreteFn(Protocol[ArrayT])
```

**运算符**

| 运算符          | 方法                  | 说明 |
| --------------- | --------------------- | ---- |
| <code>()</code> | <code>**call**</code> | —    |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/functions.py:40`

<a id="constrainfn"></a>

### `ConstrainFn`

```python
class ConstrainFn(Protocol[ArrayT])
```

**运算符**

| 运算符          | 方法                  | 说明 |
| --------------- | --------------------- | ---- |
| <code>()</code> | <code>**call**</code> | —    |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/functions.py:51`

<a id="defaultpfn"></a>

### `DefaultPFn`

```python
class DefaultPFn(Protocol[ArrayCovT])
```

**运算符**

| 运算符          | 方法                  | 说明 |
| --------------- | --------------------- | ---- |
| <code>()</code> | <code>**call**</code> | —    |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/functions.py:62`

<a id="continuousresult"></a>

### `ContinuousResult`

```python
class ContinuousResult(NamedTuple, Generic[ArrayT])
```

<a id="continuousresult-xdot"></a>

#### `xdot`

```python
xdot: ArrayT
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/functions.py:16`

<a id="continuousresult-xd_next"></a>

#### `xd_next`

```python
xd_next: ArrayT
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/functions.py:17`

<a id="continuousresult-y"></a>

#### `y`

```python
y: ArrayT
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/functions.py:18`

<a id="continuousresult-effects"></a>

#### `effects`

```python
effects: ArrayT
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/functions.py:19`

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/functions.py:15`

<a id="discreteresult"></a>

### `DiscreteResult`

```python
class DiscreteResult(NamedTuple, Generic[ArrayT])
```

<a id="discreteresult-x_next"></a>

#### `x_next`

```python
x_next: ArrayT
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/functions.py:23`

<a id="discreteresult-xd_next"></a>

#### `xd_next`

```python
xd_next: ArrayT
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/functions.py:24`

<a id="discreteresult-y"></a>

#### `y`

```python
y: ArrayT
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/functions.py:25`

<a id="discreteresult-effects"></a>

#### `effects`

```python
effects: ArrayT
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/functions.py:26`

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/functions.py:22`

<a id="casadifunctionset"></a>

### `CasadiFunctionSet`

```python
class CasadiFunctionSet(numeric: RuntimeFunctions[CasadiDMArray], sx: RuntimeFunctions[CasadiSXArray], mx: RuntimeFunctions[CasadiMXArray], continuous: ca.Function, constrain: ca.Function, discrete: ca.Function)
```

<a id="casadifunctionset-numeric"></a>

#### `numeric`

```python
numeric: RuntimeFunctions[CasadiDMArray]
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/functions.py:76`

<a id="casadifunctionset-sx"></a>

#### `sx`

```python
sx: RuntimeFunctions[CasadiSXArray]
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/functions.py:77`

<a id="casadifunctionset-mx"></a>

#### `mx`

```python
mx: RuntimeFunctions[CasadiMXArray]
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/functions.py:78`

<a id="casadifunctionset-continuous"></a>

#### `continuous`

```python
continuous: ca.Function
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/functions.py:79`

<a id="casadifunctionset-constrain"></a>

#### `constrain`

```python
constrain: ca.Function
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/functions.py:80`

<a id="casadifunctionset-discrete"></a>

#### `discrete`

```python
discrete: ca.Function
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/functions.py:81`

<a id="casadifunctionset-__init__"></a>

#### `__init__`

```python
def __init__(numeric: RuntimeFunctions[CasadiDMArray], sx: RuntimeFunctions[CasadiSXArray], mx: RuntimeFunctions[CasadiMXArray], continuous: ca.Function, constrain: ca.Function, discrete: ca.Function) -> None
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/functions.py`

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/functions.py:74`

<a id="modeldescription"></a>

### `ModelDescription`

```python
class ModelDescription(name: str, execution_order: tuple[str, ...], spaces: Mapping[str, VariableSpaceDescription], state_pairs: tuple[StatePairInfo, ...])
```

<a id="modeldescription-name"></a>

#### `name`

```python
name: str
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:67`

<a id="modeldescription-execution_order"></a>

#### `execution_order`

```python
execution_order: tuple[str, ...]
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:68`

<a id="modeldescription-spaces"></a>

#### `spaces`

```python
spaces: Mapping[str, VariableSpaceDescription]
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:69`

<a id="modeldescription-state_pairs"></a>

#### `state_pairs`

```python
state_pairs: tuple[StatePairInfo, ...]
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:70`

<a id="modeldescription-from_plan"></a>

#### `from_plan`

```python
def from_plan(plan: PyCompiledPlan, *, name: str) -> ModelDescription
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:75`

<a id="modeldescription-__init__"></a>

#### `__init__`

```python
def __init__(name: str, execution_order: tuple[str, ...], spaces: Mapping[str, VariableSpaceDescription], state_pairs: tuple[StatePairInfo, ...]) -> None
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py`

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:65`

<a id="modelinspection"></a>

### `ModelInspection`

```python
class ModelInspection(raw_plan: PyCompiledPlan, system_ir: Mapping[str, object], sources: Mapping[str, str], assets: Mapping[str, NDArray[np.generic]], runtime_files: Mapping[ArtifactFile, Path] = dict())
```

<a id="modelinspection-raw_plan"></a>

#### `raw_plan`

```python
raw_plan: PyCompiledPlan
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:138`

<a id="modelinspection-system_ir"></a>

#### `system_ir`

```python
system_ir: Mapping[str, object]
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:139`

<a id="modelinspection-sources"></a>

#### `sources`

```python
sources: Mapping[str, str]
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:140`

<a id="modelinspection-assets"></a>

#### `assets`

```python
assets: Mapping[str, NDArray[np.generic]]
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:141`

<a id="modelinspection-runtime_files"></a>

#### `runtime_files`

```python
runtime_files: Mapping[ArtifactFile, Path] = field(default_factory=dict)
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:142`

<a id="modelinspection-program_sources"></a>

#### `program_sources`

```python
program_sources: Mapping[str, str]
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:153`

<a id="modelinspection-__init__"></a>

#### `__init__`

```python
def __init__(raw_plan: PyCompiledPlan, system_ir: Mapping[str, object], sources: Mapping[str, str], assets: Mapping[str, NDArray[np.generic]], runtime_files: Mapping[ArtifactFile, Path] = dict()) -> None
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py`

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:136`

<a id="variablespacedescription"></a>

### `VariableSpaceDescription`

```python
class VariableSpaceDescription(kind: str, total_size: int, infos: tuple[VariableInfo, ...])
```

<a id="variablespacedescription-kind"></a>

#### `kind`

```python
kind: str
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:54`

<a id="variablespacedescription-total_size"></a>

#### `total_size`

```python
total_size: int
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:55`

<a id="variablespacedescription-infos"></a>

#### `infos`

```python
infos: tuple[VariableInfo, ...]
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:56`

<a id="variablespacedescription-__init__"></a>

#### `__init__`

```python
def __init__(kind: str, total_size: int, infos: tuple[VariableInfo, ...]) -> None
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py`

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:52`

<a id="statepairinfo"></a>

### `StatePairInfo`

```python
class StatePairInfo(storage: VariableInfo, tangent: VariableInfo)
```

<a id="statepairinfo-storage"></a>

#### `storage`

```python
storage: VariableInfo
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:61`

<a id="statepairinfo-tangent"></a>

#### `tangent`

```python
tangent: VariableInfo
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:62`

<a id="statepairinfo-__init__"></a>

#### `__init__`

```python
def __init__(storage: VariableInfo, tangent: VariableInfo) -> None
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py`

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:59`

<a id="targetkind"></a>

### `TargetKind`

```python
class TargetKind(StrEnum)
```

<a id="targetkind-python"></a>

#### `PYTHON`

```python
PYTHON = 'python'
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:109`

<a id="targetkind-native"></a>

#### `NATIVE`

```python
NATIVE = 'native'
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:110`

<a id="targetkind-native_batch"></a>

#### `NATIVE_BATCH`

```python
NATIVE_BATCH = 'native_batch'
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:111`

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:108`

<a id="targetprovenance"></a>

### `TargetProvenance`

```python
class TargetProvenance(kind: TargetKind, backend: str, key: str | None = None, batch_size: int | None = None)
```

<a id="targetprovenance-kind"></a>

#### `kind`

```python
kind: TargetKind
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:116`

<a id="targetprovenance-backend"></a>

#### `backend`

```python
backend: str
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:117`

<a id="targetprovenance-key"></a>

#### `key`

```python
key: str | None = None
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:118`

<a id="targetprovenance-batch_size"></a>

#### `batch_size`

```python
batch_size: int | None = None
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:119`

<a id="targetprovenance-__init__"></a>

#### `__init__`

```python
def __init__(kind: TargetKind, backend: str, key: str | None = None, batch_size: int | None = None) -> None
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py`

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:114`

<a id="numericalsettings"></a>

### `NumericalSettings`

```python
class NumericalSettings(dt: float, integrator: str, so3_integrator: SO3Integrator)
```

<a id="numericalsettings-dt"></a>

#### `dt`

```python
dt: float
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:131`

<a id="numericalsettings-integrator"></a>

#### `integrator`

```python
integrator: str
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:132`

<a id="numericalsettings-so3_integrator"></a>

#### `so3_integrator`

```python
so3_integrator: SO3Integrator
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:133`

<a id="numericalsettings-__init__"></a>

#### `__init__`

```python
def __init__(dt: float, integrator: str, so3_integrator: SO3Integrator) -> None
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py`

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:129`

<a id="variableinfo"></a>

### `VariableInfo`

```python
class VariableInfo(name: str, path: str, kind: str, dim: tuple[int, ...], unit: str, description: str, start: int, size: int, has_default: bool, manifold: ManifoldType | None = None, representation: SO3Representation | None = None)
```

一个已编译变量的用户可见元数据。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>name</code> | <code>str</code> | <code>—</code> | 变量短名称，重名时由所属路径限定。 |
| <code>path</code> | <code>str</code> | <code>—</code> | 变量完整路径，是唯一身份。 |
| <code>kind</code> | <code>str</code> | <code>—</code> | 变量空间类别，取自编译计划。 |
| <code>dim</code> | <code>tuple[int, ...]</code> | <code>—</code> | 声明维度，标量为单元素元组。 |
| <code>unit</code> | <code>str</code> | <code>—</code> | 物理单位，未知时为空字符串。 |
| <code>description</code> | <code>str</code> | <code>—</code> | 变量用途说明。 |
| <code>has_default</code> | <code>bool</code> | <code>—</code> | 是否声明了默认值。数值默认值由参数视图的 <code>default()</code> 提供。 |
| <code>manifold</code> | <code>ManifoldType \| None</code> | <code>None</code> | 流形类型，非流形变量为 <code>None</code>。 |
| <code>representation</code> | <code>SO3Representation \| None</code> | <code>None</code> | SO3 状态的表示方式，非 SO3 变量为 <code>None</code>。 |

<a id="variableinfo-name"></a>

#### `name`

```python
name: str
```

变量短名称，重名时由所属路径限定。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/variable.py:48`

<a id="variableinfo-path"></a>

#### `path`

```python
path: str
```

变量完整路径，是唯一身份。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/variable.py:51`

<a id="variableinfo-kind"></a>

#### `kind`

```python
kind: str
```

变量空间类别，取自编译计划。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/variable.py:54`

<a id="variableinfo-dim"></a>

#### `dim`

```python
dim: tuple[int, ...]
```

声明维度，标量为单元素元组。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/variable.py:57`

<a id="variableinfo-unit"></a>

#### `unit`

```python
unit: str
```

物理单位，未知时为空字符串。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/variable.py:60`

<a id="variableinfo-description"></a>

#### `description`

```python
description: str
```

变量用途说明。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/variable.py:63`

<a id="variableinfo-start"></a>

#### `start`

```python
start: int
```

在所属扁平向量中的起始下标。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/variable.py:66`

<a id="variableinfo-size"></a>

#### `size`

```python
size: int
```

占用的标量个数。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/variable.py:69`

<a id="variableinfo-has_default"></a>

#### `has_default`

```python
has_default: bool
```

是否声明了默认值。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/variable.py:72`

<a id="variableinfo-manifold"></a>

#### `manifold`

```python
manifold: ManifoldType | None = None
```

流形类型，非流形变量为 `None`。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/variable.py:75`

<a id="variableinfo-representation"></a>

#### `representation`

```python
representation: SO3Representation | None = None
```

SO3 状态的表示方式，非 SO3 变量为 `None`。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/variable.py:78`

<a id="variableinfo-stop"></a>

#### `stop`

```python
stop: int
```

扁平向量切片的结束下标（不含）。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/variable.py:82`

<a id="variableinfo-slice"></a>

#### `slice`

```python
slice: slice
```

变量在所属扁平向量中的半开区间。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/variable.py:87`

<a id="variableinfo-__init__"></a>

#### `__init__`

```python
def __init__(name: str, path: str, kind: str, dim: tuple[int, ...], unit: str, description: str, start: int, size: int, has_default: bool, manifold: ManifoldType | None = None, representation: SO3Representation | None = None) -> None
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/variable.py`

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/variable.py:32`

<a id="variableview"></a>

### `VariableView`

```python
class VariableView(*, kind: str, total_size: int, infos: tuple[VariableInfo, ...], backend: type[RuntimeOps[ArrayT]], defaults: Mapping[str, BuildValue[ArrayT]] | None = None, buildable: bool = True, readable: bool = True)
```

某个已编译扁平向量空间上的命名、后端感知视图。

`build` 用默认值或零填充缺失的切片并按计划顺序打包；`read` 切分扁平结果并通过后端的行主序 ABI 转换恢复声明的形状。除所选后端操作本身要求外，本类不复制后端数组。

**运算符**

| 运算符 | 方法 | 说明 |
| --- | --- | --- |
| <code>[]</code> | <code>**getitem**</code> | 按路径或短名称取变量元数据，等价于 <code>info</code>。 |

<a id="variableview-__init__"></a>

#### `__init__`

```python
def __init__(*, kind: str, total_size: int, infos: tuple[VariableInfo, ...], backend: type[RuntimeOps[ArrayT]], defaults: Mapping[str, BuildValue[ArrayT]] | None = None, buildable: bool = True, readable: bool = True)
```

按编译计划与后端构造视图。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>plan</code> | — | <code>—</code> | 变量空间计划，提供路径、切片、流形与默认值信息。 |
| <code>backend</code> | <code>type[RuntimeOps[ArrayT]]</code> | <code>—</code> | 负责数组构造、切片与扁平化的后端实现。 |
| <code>defaults</code> | <code>Mapping[str, BuildValue[ArrayT]] \| None</code> | <code>None</code> | 按完整路径给出的默认值，<code>None</code> 表示没有默认值。 |
| <code>buildable</code> | <code>bool</code> | <code>True</code> | 是否允许 <code>build</code> 打包该空间，默认为 <code>True</code>。 |
| <code>readable</code> | <code>bool</code> | <code>True</code> | 是否允许 <code>read</code> 解析该空间，默认为 <code>True</code>。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/variable.py:141`

<a id="variableview-kind"></a>

#### `kind`

```python
kind = kind
```

变量空间类别，取自编译计划。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/variable.py:161`

<a id="variableview-total_size"></a>

#### `total_size`

```python
total_size = total_size
```

该空间的标量总数。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/variable.py:163`

<a id="variableview-keys"></a>

#### `keys`

```python
keys: list[str]
```

按存储顺序返回全部变量的完整路径。

**返回**

| 类型                   | 说明                               |
| ---------------------- | ---------------------------------- |
| <code>list[str]</code> | 完整路径列表，顺序与扁平向量一致。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/variable.py:177`

<a id="variableview-names"></a>

#### `names`

```python
names: list[str]
```

按存储顺序返回全部变量的短名称。

**返回**

| 类型                   | 说明                                 |
| ---------------------- | ------------------------------------ |
| <code>list[str]</code> | 短名称列表，重名时已被所属路径限定。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/variable.py:186`

<a id="variableview-infos"></a>

#### `infos`

```python
infos: tuple[VariableInfo, ...]
```

按存储顺序返回全部变量的元数据。

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>tuple[VariableInfo, ...]</code> | <code>VariableInfo</code> 列表，顺序与扁平向量一致。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/variable.py:195`

<a id="variableview-layout_rows"></a>

#### `layout_rows`

```python
def layout_rows() -> tuple[VariableInfo, ...]
```

返回带扁平切片信息的布局行，供文档表格使用。

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>VariableInfo</code> | 每行一个字典，包含名称、路径、维度、单位、描述、默认值、流形、 |
| <code>...</code> | 表示方式以及 <code>start</code>、<code>stop</code>、<code>size</code> 三个切片字段。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/variable.py:203`

<a id="variableview-info"></a>

#### `info`

```python
def info(key_or_name: str) -> VariableInfo
```

按完整路径或短名称查询单个变量的元数据。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>key_or_name</code> | <code>str</code> | <code>—</code> | 变量的完整路径或短名称。 |

**返回**

| 类型                      | 说明                                 |
| ------------------------- | ------------------------------------ |
| <code>VariableInfo</code> | 该变量的 <code>VariableInfo</code>。 |

**异常**

| 类型                  | 说明                                 |
| --------------------- | ------------------------------------ |
| <code>KeyError</code> | 当路径与短名称都匹配不到变量时抛出。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/variable.py:212`

<a id="variableview-resolve"></a>

#### `resolve`

```python
def resolve(key_or_name: str) -> list[str]
```

把完整路径或短名称解析为规范完整路径。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>key_or_name</code> | <code>str</code> | <code>—</code> | 变量的完整路径或短名称。 |

**返回**

| 类型                   | 说明                             |
| ---------------------- | -------------------------------- |
| <code>list[str]</code> | 只含该变量完整路径的单元素列表。 |

**异常**

| 类型                  | 说明                                 |
| --------------------- | ------------------------------------ |
| <code>KeyError</code> | 当路径与短名称都匹配不到变量时抛出。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/variable.py:226`

<a id="variableview-build"></a>

#### `build`

```python
def build(values: Mapping[str | VariableInfo, BuildValue[ArrayT]] | None = None) -> ArrayT
```

按计划顺序打包全部变量，缺失切片用默认值或零填充。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>values</code> | <code>Mapping[str \| VariableInfo, BuildValue[ArrayT]] \| None</code> | <code>None</code> | 变量路径、短名称或 <code>VariableInfo</code> 到值的映射；缺省为 <code>None</code>， 表示全部使用默认值或零。 |

**返回**

| 类型                | 说明                           |
| ------------------- | ------------------------------ |
| <code>ArrayT</code> | 按计划顺序排列的扁平后端向量。 |

**异常**

| 类型                    | 说明                                       |
| ----------------------- | ------------------------------------------ |
| <code>TypeError</code>  | 当该空间不允许 <code>build</code> 时抛出。 |
| <code>ValueError</code> | 当某个值无法转换为该变量的声明形状时抛出。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/variable.py:244`

<a id="variableview-read"></a>

#### `read`

```python
def read(flat: ArrayT | NDArray[Any], *, by: Literal['name', 'path'] = 'name') -> dict[str, ArrayT] | dict[str, NDArray[Any]]
```

把扁平向量切分为变量字典，并恢复声明的维度。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>flat</code> | <code>ArrayT \| NDArray[Any]</code> | <code>—</code> | 按计划顺序排列的扁平向量。 |
| <code>by</code> | <code>Literal['name', 'path']</code> | <code>'name'</code> | 返回字典的键类型，<code>"name"</code> 用短名称，<code>"path"</code> 用完整路径， 默认为 <code>"name"</code>。 |

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>dict[str, ArrayT] \| dict[str, NDArray[Any]]</code> | 短名称或完整路径到切片值的字典，多维变量已重塑回声明维度。 |

**异常**

| 类型 | 说明 |
| --- | --- |
| <code>TypeError</code> | 当该空间不允许 <code>read</code> 时抛出。 |
| <code>ValueError</code> | 当 <code>by</code> 不是 <code>"name"</code> 或 <code>"path"</code>，或扁平向量长度不符时抛出。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/variable.py:307`

<a id="variableview-default"></a>

#### `default`

```python
def default() -> ArrayT
```

返回参数空间默认值的扁平向量。

**返回**

| 类型                | 说明                           |
| ------------------- | ------------------------------ |
| <code>ArrayT</code> | 按计划顺序排列的默认参数向量。 |

**异常**

| 类型                   | 说明                                         |
| ---------------------- | -------------------------------------------- |
| <code>TypeError</code> | 当该空间不是参数空间 <code>p</code> 时抛出。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/variable.py:365`

<a id="variableview-slice_for"></a>

#### `slice_for`

```python
def slice_for(key_or_name: str) -> slice
```

返回指定变量在扁平向量中的切片。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>key_or_name</code> | <code>str</code> | <code>—</code> | 变量的完整路径或短名称。 |

**返回**

| 类型               | 说明                                       |
| ------------------ | ------------------------------------------ |
| <code>slice</code> | 覆盖该变量元素的 <code>slice</code> 对象。 |

**异常**

| 类型                  | 说明                                 |
| --------------------- | ------------------------------------ |
| <code>KeyError</code> | 当路径与短名称都匹配不到变量时抛出。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/variable.py:378`

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/variable.py:133`
