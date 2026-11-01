# fly_ruler_core.runtime

> 本页由 `fr-docs gen-api` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

fly_ruler_core 的运行时公开入口。

导出已编译模型的向量视图（`CompiledModel`、`VariableView`、`VariableInfo`）以及后端数组与取值类型别名，供模型代码在不接触编译计划细节的情况下读写扁平 ABI 向量。

## 公开成员

| 名称 | 类型 | 定义位置 |
| --- | --- | --- |
| [`EntryOptimization`](#entryoptimization) | 类 | 本页 |
| [`OptimizationReport`](#optimizationreport) | 类 | 本页 |
| [`RemovedBranch`](#removedbranch) | 类 | 本页 |
| [`NumpyArray`](#numpyarray) | 类型别名 | 本页 |
| [`TorchArray`](#torcharray) | 类型别名 | 本页 |
| [`JaxArray`](#jaxarray) | 类型别名 | 本页 |
| [`CasadiArray`](#casadiarray) | 类型别名 | 本页 |
| [`CasadiDMArray`](#casadidmarray) | 类型别名 | 本页 |
| [`CasadiSXArray`](#casadisxarray) | 类型别名 | 本页 |
| [`CasadiMXArray`](#casadimxarray) | 类型别名 | 本页 |
| [`BuildValue`](#buildvalue) | 类型别名 | 本页 |
| [`RuntimeInput`](#runtimeinput) | 类型别名 | 本页 |
| [`CompiledModel`](#compiledmodel) | 类 | 本页 |
| [`NativeModel`](#nativemodel) | 类 | 本页 |
| [`TorchModel`](#torchmodel) | 类 | 本页 |
| [`BatchModel`](#batchmodel) | 类 | 本页 |
| [`BatchVariableView`](#batchvariableview) | 类 | 本页 |
| [`CasadiModel`](#casadimodel) | 类 | 本页 |
| [`CasadiFunctionView`](#casadifunctionview) | 类 | 本页 |
| [`RuntimeFunctions`](#runtimefunctions) | 类 | 本页 |
| [`StepFn`](#stepfn) | 类 | 本页 |
| [`DiscreteFn`](#discretefn) | 类 | 本页 |
| [`FlowFn`](#flowfn) | 类 | 本页 |
| [`ObserveFn`](#observefn) | 类 | 本页 |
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

<a id="entryoptimization"></a>

### `EntryOptimization`

```python
class EntryOptimization(entry: str, total: int, retained: int)
```

一个执行入口的表达式根数量。

<a id="entryoptimization-entry"></a>

#### `entry`

```python
entry: str
```

连续、动力学、转移、约束或观测入口名称。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/optimization.py:22`

<a id="entryoptimization-total"></a>

#### `total`

```python
total: int
```

未裁切时的表达式根数量。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/optimization.py:24`

<a id="entryoptimization-retained"></a>

#### `retained`

```python
retained: int
```

依赖分析后保留的表达式根数量。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/optimization.py:26`

<a id="entryoptimization-__init__"></a>

#### `__init__`

```python
def __init__(entry: str, total: int, retained: int) -> None
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/optimization.py`

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/optimization.py:18`

<a id="optimizationreport"></a>

### `OptimizationReport`

```python
class OptimizationReport(enabled: bool, removed_branches: tuple[RemovedBranch, ...], entries: tuple[EntryOptimization, ...])
```

编译策略和各入口依赖裁切结果。

<a id="optimizationreport-enabled"></a>

#### `enabled`

```python
enabled: bool
```

是否启用 FlyRuler 依赖裁切。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/optimization.py:34`

<a id="optimizationreport-removed_branches"></a>

#### `removed_branches`

```python
removed_branches: tuple[RemovedBranch, ...]
```

全部执行入口均不需要的计算；顺序按路径固定。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/optimization.py:36`

<a id="optimizationreport-entries"></a>

#### `entries`

```python
entries: tuple[EntryOptimization, ...]
```

各生成入口的表达式根统计。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/optimization.py:38`

<a id="optimizationreport-__init__"></a>

#### `__init__`

```python
def __init__(enabled: bool, removed_branches: tuple[RemovedBranch, ...], entries: tuple[EntryOptimization, ...]) -> None
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/optimization.py`

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/optimization.py:30`

<a id="removedbranch"></a>

### `RemovedBranch`

```python
class RemovedBranch(path: str, reason: str)
```

没有到达任何执行入口保留根的内部计算。

<a id="removedbranch-path"></a>

#### `path`

```python
path: str
```

被移除计算的完整变量路径。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/optimization.py:12`

<a id="removedbranch-reason"></a>

#### `reason`

```python
reason: str
```

移除原因，不涉及代数或默认值推断。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/optimization.py:14`

<a id="removedbranch-__init__"></a>

#### `__init__`

```python
def __init__(path: str, reason: str) -> None
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/optimization.py`

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/optimization.py:8`

<a id="numpyarray"></a>

### `NumpyArray`

```python
type NumpyArray = NDArray[np.float64]
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/backend.py:24`

<a id="torcharray"></a>

### `TorchArray`

```python
type TorchArray = Any
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/backend.py:48`

<a id="jaxarray"></a>

### `JaxArray`

```python
type JaxArray = Any
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/backend.py:49`

<a id="casadiarray"></a>

### `CasadiArray`

```python
type CasadiArray = Any
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/backend.py:50`

<a id="casadidmarray"></a>

### `CasadiDMArray`

```python
type CasadiDMArray = Any
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/backend.py:51`

<a id="casadisxarray"></a>

### `CasadiSXArray`

```python
type CasadiSXArray = Any
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/backend.py:52`

<a id="casadimxarray"></a>

### `CasadiMXArray`

```python
type CasadiMXArray = Any
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/backend.py:53`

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
class CompiledModel
```

某个编译后端的可执行函数，以及覆盖全部扁平 ABI 向量的路径视图。

初始化时参数 payload 引用被解析一次并作为 `p` 的默认值。`x/xd/u/p.build` 把命名值转换为后端原生的扁平向量，`x/xd/y/effects.read` 执行反向映射；生成的数值函数本身只接受扁平向量。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>functions</code> | <code>RuntimeFunctions[ArrayT]</code> | <code>—</code> | 后端运行函数集合。 |
| <code>description</code> | <code>ModelDescription</code> | <code>—</code> | Rust 编译计划提取的变量空间与执行顺序。 |
| <code>inspect</code> | <code>ModelInspection</code> | <code>—</code> | 编译计划、系统 IR、源码、资源与运行文件检查视图。 |
| <code>provenance</code> | <code>TargetProvenance</code> | <code>—</code> | 编译目标、后端和 artifact 内容键。 |
| <code>settings</code> | <code>NumericalSettings</code> | <code>—</code> | 积分方法与时间设置。 |
| <code>backend</code> | <code>Backend[ArrayT]</code> | <code>—</code> | 负责数组构造与宿主转换的后端实现。 |
| <code>artifact</code> | <code>Artifact \| None</code> | <code>None</code> | 编译产物的来源信息，没有持久化产物时为 <code>None</code>。 |
| <code>compilation_report</code> | <code>CompilationReport \| None</code> | <code>None</code> | 编译过程报告，未收集时为 <code>None</code>。 |

<a id="compiledmodel-optimization"></a>

#### `optimization`

```python
optimization: OptimizationReport
```

返回只读依赖裁切报告；统计按表达式根计数。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:277`

<a id="compiledmodel-functions"></a>

#### `functions`

```python
functions: RuntimeFunctions[ArrayT]
```

当前 backend 上的连续、离散、约束与默认参数函数。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:283`

<a id="compiledmodel-description"></a>

#### `description`

```python
description: ModelDescription
```

模型路径、执行顺序与向量布局描述。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:286`

<a id="compiledmodel-inspect"></a>

#### `inspect`

```python
inspect: ModelInspection
```

IR、生成源码、资源与运行文件的检查视图。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:289`

<a id="compiledmodel-provenance"></a>

#### `provenance`

```python
provenance: TargetProvenance
```

目标类别、backend 与缓存身份。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:292`

<a id="compiledmodel-settings"></a>

#### `settings`

```python
settings: NumericalSettings
```

积分器、步长与 SO(3) 积分设置。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:295`

<a id="compiledmodel-backend"></a>

#### `backend`

```python
backend: Backend[ArrayT]
```

负责数组构造、扁平化与宿主转换的后端实现。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:298`

<a id="compiledmodel-artifact"></a>

#### `artifact`

```python
artifact: Artifact | None = None
```

编译产物的来源信息，没有持久化产物时为 `None`。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:301`

<a id="compiledmodel-compilation_report"></a>

#### `compilation_report`

```python
compilation_report: CompilationReport | None = None
```

编译过程报告，未收集时为 `None`。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:304`

<a id="compiledmodel-x"></a>

#### `x`

```python
x: VariableView[ArrayT] = field(init=False)
```

状态空间视图，按计划顺序暴露全部状态切片。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:307`

<a id="compiledmodel-xdot"></a>

#### `xdot`

```python
xdot: VariableView[ArrayT] = field(init=False)
```

状态导数空间视图，坐标由动力学声明而非由 `x` 长度推断。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:310`

<a id="compiledmodel-xd"></a>

#### `xd`

```python
xd: VariableView[ArrayT] = field(init=False)
```

离散状态空间视图，用于逐步更新的状态量。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:313`

<a id="compiledmodel-u"></a>

#### `u`

```python
u: VariableView[ArrayT] = field(init=False)
```

输入空间视图，覆盖全部外部输入切片。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:316`

<a id="compiledmodel-p"></a>

#### `p`

```python
p: VariableView[ArrayT] = field(init=False)
```

参数空间视图，缺失取值由 `param_defaults` 提供默认值。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:319`

<a id="compiledmodel-y"></a>

#### `y`

```python
y: VariableView[ArrayT] = field(init=False)
```

输出空间视图，只读，不参与 `build` 打包。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:322`

<a id="compiledmodel-effects"></a>

#### `effects`

```python
effects: VariableView[ArrayT] = field(init=False)
```

效应空间视图，只读，汇总非状态、非输出的副作用量。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:325`

<a id="compiledmodel-observe_fn"></a>

#### `observe_fn`

```python
observe_fn: ObserveFn[ArrayT]
```

只求当前输出；不推进状态或求无关动力学和效应。

输入沿用 t/x/xd/u/p，返回值沿用 y 的布局。旧产物缺少此入口时需重新编译。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:363`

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

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:373`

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

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:382`

<a id="compiledmodel-flow_fn"></a>

#### `flow_fn`

```python
flow_fn: FlowFn[ArrayT]
```

返回可变时长连续流函数。

**异常**

| 类型                      | 说明                                   |
| ------------------------- | -------------------------------------- |
| <code>RuntimeError</code> | 生成模块没有可变时长连续流函数时抛出。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:396`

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

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:407`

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

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:421`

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

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:430`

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

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:439`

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

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:448`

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

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:457`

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

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:466`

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

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:475`

<a id="compiledmodel-state_pairs"></a>

#### `state_pairs`

```python
state_pairs: tuple[StatePairInfo, ...]
```

返回按完整路径配对的存储状态与切空间导数元数据。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:484`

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

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:489`

<a id="compiledmodel-dt"></a>

#### `dt`

```python
dt: float
```

返回离散化步长，单位为秒。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:506`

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

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:510`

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

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:560`

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:257`

<a id="nativemodel"></a>

### `NativeModel`

```python
class NativeModel
```

由本机 native 扩展执行的 NumPy ABI 模型。

> [!NOTE]
>
> 新编译产物每次编译/加载模型均拥有独立执行上下文，代码和只读资源共享。不同实例可在线程中并行计算，同一实例的全部 native 入口内部串行。计算期间释放 GIL；调用者不得同时修改输入数组。仿真状态仍显式传入。旧产物维持原有模块级工作区行为；重新编译后获得实例并发能力。自定义原生算子及其依赖需自行保证跨实例可重入。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:600`

<a id="torchmodel"></a>

### `TorchModel`

```python
class TorchModel
```

使用模型级设备与精度执行的可微 PyTorch 模型。

<a id="torchmodel-batched"></a>

#### `batched`

```python
def batched(*, batch_size: int) -> BatchModel[TorchArray]
```

创建固定批大小的轻量视图，复用已有编译函数。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>batch_size</code> | <code>int</code> | <code>—</code> | 每次调用的样本数，必须大于零。 |

**返回**

| 类型                                | 说明                             |
| ----------------------------------- | -------------------------------- |
| <code>BatchModel[TorchArray]</code> | 保持自动微分依赖的批量模型视图。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:586`

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:580`

<a id="batchmodel"></a>

### `BatchModel`

```python
class BatchModel
```

由固定批量大小的后端函数执行的模型视图。

每次函数调用都接收批量矩阵，首维必须等于 `batch_size`；`x`、`xd` 逐行， `u`、`p` 可共享或逐行，`t0` 与流时长可共享标量或逐行 `(B, 1)`。native 目标保持逐行 C ABI，PyTorch 目标在逐行张量上保留自动微分依赖。

<a id="batchmodel-functions"></a>

#### `functions`

```python
functions: RuntimeFunctions[ArrayT]
```

批量模块的运行函数。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/batch.py:762`

<a id="batchmodel-description"></a>

#### `description`

```python
description: ModelDescription
```

模型路径、执行顺序与变量空间描述。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/batch.py:764`

<a id="batchmodel-inspect"></a>

#### `inspect`

```python
inspect: ModelInspection
```

IR、生成源码、资源与运行文件的检查视图。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/batch.py:766`

<a id="batchmodel-provenance"></a>

#### `provenance`

```python
provenance: TargetProvenance
```

批量目标和批量大小来源。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/batch.py:768`

<a id="batchmodel-settings"></a>

#### `settings`

```python
settings: NumericalSettings
```

积分方法与时间步长。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/batch.py:770`

<a id="batchmodel-backend"></a>

#### `backend`

```python
backend: Backend[ArrayT]
```

批量视图使用的数组运行时。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/batch.py:772`

<a id="batchmodel-batch_size"></a>

#### `batch_size`

```python
batch_size: int
```

每次函数调用中的模型实例数。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/batch.py:774`

<a id="batchmodel-artifact"></a>

#### `artifact`

```python
artifact: Artifact | None = None
```

批量 artifact 来源；关闭缓存时为 `None`。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/batch.py:776`

<a id="batchmodel-compilation_report"></a>

#### `compilation_report`

```python
compilation_report: CompilationReport | None = None
```

编译过程报告；未收集时为 `None`。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/batch.py:778`

<a id="batchmodel-x"></a>

#### `x`

```python
x: BatchVariableView[ArrayT] = field(init=False)
```

连续状态的批量变量视图。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/batch.py:781`

<a id="batchmodel-xdot"></a>

#### `xdot`

```python
xdot: BatchVariableView[ArrayT] = field(init=False)
```

状态导数的批量变量视图。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/batch.py:783`

<a id="batchmodel-xd"></a>

#### `xd`

```python
xd: BatchVariableView[ArrayT] = field(init=False)
```

离散状态的批量变量视图。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/batch.py:785`

<a id="batchmodel-u"></a>

#### `u`

```python
u: BatchVariableView[ArrayT] = field(init=False)
```

输入的批量变量视图。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/batch.py:787`

<a id="batchmodel-p"></a>

#### `p`

```python
p: BatchVariableView[ArrayT] = field(init=False)
```

参数的批量变量视图，缺失值由参数默认值填充。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/batch.py:789`

<a id="batchmodel-y"></a>

#### `y`

```python
y: BatchVariableView[ArrayT] = field(init=False)
```

输出的批量变量视图。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/batch.py:791`

<a id="batchmodel-effects"></a>

#### `effects`

```python
effects: BatchVariableView[ArrayT] = field(init=False)
```

效应量的批量变量视图。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/batch.py:793`

<a id="batchmodel-optimization"></a>

#### `optimization`

```python
optimization: OptimizationReport
```

返回与单样本布局相同的只读依赖裁切报告。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/batch.py:854`

<a id="batchmodel-dt"></a>

#### `dt`

```python
dt: float
```

返回离散化步长，单位为秒。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/batch.py:861`

<a id="batchmodel-state_pairs"></a>

#### `state_pairs`

```python
state_pairs: tuple[StatePairInfo, ...]
```

返回按完整路径配对的状态存储与切空间导数元数据。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/batch.py:866`

<a id="batchmodel-n_x"></a>

#### `n_x`

```python
n_x: int
```

返回单个模型实例的状态向量标量数。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/batch.py:871`

<a id="batchmodel-n_xdot"></a>

#### `n_xdot`

```python
n_xdot: int
```

返回单个模型实例的状态导数向量标量数。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/batch.py:876`

<a id="batchmodel-n_xd"></a>

#### `n_xd`

```python
n_xd: int
```

返回单个模型实例的离散状态向量标量数。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/batch.py:881`

<a id="batchmodel-n_u"></a>

#### `n_u`

```python
n_u: int
```

返回单个模型实例的输入向量标量数。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/batch.py:886`

<a id="batchmodel-n_p"></a>

#### `n_p`

```python
n_p: int
```

返回单个模型实例的参数向量标量数。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/batch.py:891`

<a id="batchmodel-n_y"></a>

#### `n_y`

```python
n_y: int
```

返回单个模型实例的输出向量标量数。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/batch.py:896`

<a id="batchmodel-n_e"></a>

#### `n_e`

```python
n_e: int
```

返回单个模型实例的效应向量标量数。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/batch.py:901`

<a id="batchmodel-to_numpy"></a>

#### `to_numpy`

```python
def to_numpy(value: BatchValue[ArrayT], *, copy: bool = True) -> NumpyArray
```

把批量后端值转换为宿主 NumPy 数组，保留其形状。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>value</code> | <code>BatchValue[ArrayT]</code> | <code>—</code> | 后端数组、宿主序列或数值标量。 |
| <code>copy</code> | <code>bool</code> | <code>True</code> | 是否复制数据，默认 <code>True</code>。 |

**返回**

| 类型                    | 说明                                |
| ----------------------- | ----------------------------------- |
| <code>NumpyArray</code> | 可用于记录或数值检查的 NumPy 数组。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/batch.py:905`

<a id="batchmodel-dump"></a>

#### `dump`

```python
def dump() -> dict[str, object]
```

返回模型的可序列化摘要。

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>dict[str, object]</code> | 含后端、目标、步长、单实例维度、执行顺序、artifact 键与批大小的字典。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/batch.py:917`

<a id="batchmodel-continuous_fn"></a>

#### `continuous_fn`

```python
continuous_fn: StepFn[ArrayT]
```

返回检查 batch 输入形状后的连续动力学与输出函数。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/batch.py:950`

<a id="batchmodel-discrete_fn"></a>

#### `discrete_fn`

```python
discrete_fn: DiscreteFn[ArrayT]
```

返回检查 batch 输入形状后执行一步更新的函数。

**异常**

| 类型                      | 说明                         |
| ------------------------- | ---------------------------- |
| <code>RuntimeError</code> | 批量模块没有离散函数时抛出。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/batch.py:963`

<a id="batchmodel-observe_fn"></a>

#### `observe_fn`

```python
observe_fn: ObserveFn[ArrayT]
```

返回检查 batch 输入形状后执行纯观测的函数。

**异常**

| 类型                      | 说明                           |
| ------------------------- | ------------------------------ |
| <code>RuntimeError</code> | 批量模块没有纯观测函数时抛出。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/batch.py:983`

<a id="batchmodel-constrain_fn"></a>

#### `constrain_fn`

```python
constrain_fn: ConstrainFn[ArrayT]
```

返回检查 batch 输入形状后执行状态约束的函数。

**异常**

| 类型                      | 说明                         |
| ------------------------- | ---------------------------- |
| <code>RuntimeError</code> | 批量模块没有约束函数时抛出。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/batch.py:1005`

<a id="batchmodel-flow_fn"></a>

#### `flow_fn`

```python
flow_fn: FlowFn[ArrayT]
```

返回检查 batch 形状后推进可变时长物理流的函数。

**异常**

| 类型                      | 说明                       |
| ------------------------- | -------------------------- |
| <code>RuntimeError</code> | 批量模块没有流函数时抛出。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/batch.py:1027`

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/batch.py:753`

<a id="batchvariableview"></a>

### `BatchVariableView`

```python
class BatchVariableView
```

定长 batch 扁平向量空间的路径索引与打包视图。

**运算符**

| 运算符 | 方法 | 说明 |
| --- | --- | --- |
| <code>[]</code> | <code>&#95;&#95;getitem&#95;&#95;</code> | 按路径或短名称查找变量元数据，等价于 <code>info()</code>。 |

<a id="batchvariableview-infos"></a>

#### `infos`

```python
infos: tuple[VariableInfo, ...]
```

按向量存储顺序排列的变量元数据。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/batch.py:215`

<a id="batchvariableview-total_size"></a>

#### `total_size`

```python
total_size: int
```

单个模型实例的空间标量总数。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/batch.py:217`

<a id="batchvariableview-batch_size"></a>

#### `batch_size`

```python
batch_size: int
```

每批模型实例数。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/batch.py:219`

<a id="batchvariableview-kind"></a>

#### `kind`

```python
kind: str
```

空间名称，例如 `x`、`u` 或 `p`。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/batch.py:221`

<a id="batchvariableview-backend"></a>

#### `backend`

```python
backend: type[RuntimeOps[ArrayT]] | None = None
```

负责构造、切片与拼接的后端操作；`None` 表示 NumPy 默认实现。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/batch.py:225`

<a id="batchvariableview-keys"></a>

#### `keys`

```python
keys: tuple[str, ...]
```

按存储顺序返回变量完整路径。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/batch.py:240`

<a id="batchvariableview-names"></a>

#### `names`

```python
names: tuple[str, ...]
```

按存储顺序返回变量短名称。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/batch.py:245`

<a id="batchvariableview-info"></a>

#### `info`

```python
def info(key_or_name: str) -> VariableInfo
```

按完整路径或短名称查找变量。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>key_or_name</code> | <code>str</code> | <code>—</code> | 完整路径或短名称。 |

**返回**

| 类型                      | 说明               |
| ------------------------- | ------------------ |
| <code>VariableInfo</code> | 匹配变量的元数据。 |

**异常**

| 类型                  | 说明               |
| --------------------- | ------------------ |
| <code>KeyError</code> | 未找到变量时抛出。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/batch.py:249`

<a id="batchvariableview-resolve"></a>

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

| 类型                   | 说明                               |
| ---------------------- | ---------------------------------- |
| <code>list[str]</code> | 只含匹配变量完整路径的单元素列表。 |

**异常**

| 类型                  | 说明               |
| --------------------- | ------------------ |
| <code>KeyError</code> | 未找到变量时抛出。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/batch.py:268`

<a id="batchvariableview-slice_for"></a>

#### `slice_for`

```python
def slice_for(key_or_name: str) -> slice
```

返回变量在单模型扁平向量中的半开区间。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>key_or_name</code> | <code>str</code> | <code>—</code> | 完整路径或短名称。 |

**返回**

| 类型               | 说明                                  |
| ------------------ | ------------------------------------- |
| <code>slice</code> | 覆盖该变量元素的 <code>slice</code>。 |

**异常**

| 类型                  | 说明               |
| --------------------- | ------------------ |
| <code>KeyError</code> | 未找到变量时抛出。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/batch.py:286`

<a id="batchvariableview-build"></a>

#### `build`

```python
def build(values: Mapping[BatchKey, BatchValue[ArrayT]] | None = None) -> ArrayT
```

把各变量值打包为形状 `(batch_size, total_size)` 的矩阵。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>values</code> | <code>Mapping[BatchKey, BatchValue[ArrayT]] \| None</code> | <code>None</code> | 以完整路径、短名称或 <code>VariableInfo</code> 为键的批量值映射； 缺失值使用参数默认值或零。 |

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>ArrayT</code> | 后端原生 <code>(batch_size, total_size)</code> 矩阵，每行对应一个模型实例。 |

**异常**

| 类型 | 说明 |
| --- | --- |
| <code>KeyError</code> | 出现未知变量时抛出。 |
| <code>ValueError</code> | 某变量值不符合 <code>(batch_size, *dim)</code> 形状时抛出。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/batch.py:300`

<a id="batchvariableview-read"></a>

#### `read`

```python
def read(flat: BatchValue[ArrayT], *, by: str = 'name') -> dict[str, ArrayT]
```

把批量扁平矩阵拆成按路径或短名称索引的变量数组。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>flat</code> | <code>BatchValue[ArrayT]</code> | <code>—</code> | 形状为 <code>(batch_size, total_size)</code> 的矩阵。 |
| <code>by</code> | <code>str</code> | <code>'name'</code> | 返回键类型，<code>"name"</code> 或 <code>"path"</code>，默认为 <code>"name"</code>。 |

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>dict[str, ArrayT]</code> | 键到形状 <code>(batch_size, *dim)</code> 的后端数组映射。 |

**异常**

| 类型                    | 说明                                   |
| ----------------------- | -------------------------------------- |
| <code>ValueError</code> | 键类型无效或输入矩阵形状不匹配时抛出。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/batch.py:361`

<a id="batchvariableview-default"></a>

#### `default`

```python
def default() -> ArrayT
```

返回参数空间默认值，按行复制到整个 batch。

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>ArrayT</code> | 形状为 <code>(batch_size, total_size)</code> 的默认参数矩阵。 |

**异常**

| 类型                   | 说明                                       |
| ---------------------- | ------------------------------------------ |
| <code>TypeError</code> | 该视图不是参数空间 <code>p</code> 时抛出。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/batch.py:395`

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/batch.py:211`

<a id="casadimodel"></a>

### `CasadiModel`

```python
class CasadiModel
```

数值执行使用 CasADi DM，另提供 SX 与 MX 符号函数视图。

<a id="casadimodel-function_set"></a>

#### `function_set`

```python
function_set: CasadiFunctionSet = field(kw_only=True)
```

同一 CasADi 编译生成的 DM、SX、MX 函数组集合。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:741`

<a id="casadimodel-sx"></a>

#### `sx`

```python
sx: CasadiFunctionView[CasadiSXArray]
```

返回基于 CasADi SX 表达式的函数与变量视图。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:757`

<a id="casadimodel-mx"></a>

#### `mx`

```python
mx: CasadiFunctionView[CasadiMXArray]
```

返回基于 CasADi MX 图的函数与变量视图。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:772`

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:737`

<a id="casadifunctionview"></a>

### `CasadiFunctionView`

```python
class CasadiFunctionView
```

用指定符号类型和变量布局包装一组 CasADi 运行函数。

<a id="casadifunctionview-functions"></a>

#### `functions`

```python
functions: RuntimeFunctions[ArrayT]
```

该符号类型上的运行函数集合。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:629`

<a id="casadifunctionview-description"></a>

#### `description`

```python
description: ModelDescription
```

函数使用的模型布局与完整路径。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:631`

<a id="casadifunctionview-runtime"></a>

#### `runtime`

```python
runtime: type[RuntimeOps[ArrayT]]
```

构造和切分相应 CasADi 数组的运行时操作。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:633`

<a id="casadifunctionview-x"></a>

#### `x`

```python
x: VariableView[ArrayT] = field(init=False)
```

连续状态空间的路径与切片视图。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:639`

<a id="casadifunctionview-xdot"></a>

#### `xdot`

```python
xdot: VariableView[ArrayT] = field(init=False)
```

状态导数空间的路径与切片视图。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:641`

<a id="casadifunctionview-xd"></a>

#### `xd`

```python
xd: VariableView[ArrayT] = field(init=False)
```

离散状态空间的路径与切片视图。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:643`

<a id="casadifunctionview-u"></a>

#### `u`

```python
u: VariableView[ArrayT] = field(init=False)
```

输入空间的路径与切片视图。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:645`

<a id="casadifunctionview-p"></a>

#### `p`

```python
p: VariableView[ArrayT] = field(init=False)
```

参数空间的路径与切片视图，包含编译得到的默认值。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:647`

<a id="casadifunctionview-y"></a>

#### `y`

```python
y: VariableView[ArrayT] = field(init=False)
```

只读输出空间的路径与切片视图。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:649`

<a id="casadifunctionview-effects"></a>

#### `effects`

```python
effects: VariableView[ArrayT] = field(init=False)
```

只读效应空间的路径与切片视图。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:651`

<a id="casadifunctionview-observe_fn"></a>

#### `observe_fn`

```python
observe_fn: ObserveFn[ArrayT]
```

只求当前输出；不推进状态或求无关动力学和效应。

输入沿用 t/x/xd/u/p，返回值沿用 y 的布局。旧产物缺少此入口时需重新编译。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:696`

<a id="casadifunctionview-continuous_fn"></a>

#### `continuous_fn`

```python
continuous_fn: StepFn[ArrayT]
```

返回当前符号类型的连续函数。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:706`

<a id="casadifunctionview-discrete_fn"></a>

#### `discrete_fn`

```python
discrete_fn: DiscreteFn[ArrayT] | None
```

返回一步离散函数；模型未生成时为 `None`。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:711`

<a id="casadifunctionview-flow_fn"></a>

#### `flow_fn`

```python
flow_fn: FlowFn[ArrayT]
```

返回当前符号类型的可变时长连续流函数。

**异常**

| 类型                      | 说明                                   |
| ------------------------- | -------------------------------------- |
| <code>RuntimeError</code> | 函数集合没有可变时长连续流函数时抛出。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:716`

<a id="casadifunctionview-constrain_fn"></a>

#### `constrain_fn`

```python
constrain_fn: ConstrainFn[ArrayT] | None
```

返回状态约束函数；模型未声明约束时为 `None`。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:727`

<a id="casadifunctionview-state_pairs"></a>

#### `state_pairs`

```python
state_pairs: tuple[StatePairInfo, ...]
```

返回按完整路径配对的存储状态与切空间导数元数据。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:732`

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:625`

<a id="runtimefunctions"></a>

### `RuntimeFunctions`

```python
class RuntimeFunctions(continuous_fn: StepFn[ArrayT], discrete_fn: DiscreteFn[ArrayT] | None = None, constrain_fn: ConstrainFn[ArrayT] | None = None, default_p_fn: DefaultPFn[ArrayT] | None = None, flow_fn: FlowFn[ArrayT] | None = None, observe_fn: ObserveFn[ArrayT] | None = None)
```

单个后端的运行函数集合；流、离散、约束和参数默认函数可以缺省。

<a id="runtimefunctions-continuous_fn"></a>

#### `continuous_fn`

```python
continuous_fn: StepFn[ArrayT]
```

连续动力学与输出函数。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/functions.py:109`

<a id="runtimefunctions-discrete_fn"></a>

#### `discrete_fn`

```python
discrete_fn: DiscreteFn[ArrayT] | None = None
```

可选的一步离散更新函数。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/functions.py:111`

<a id="runtimefunctions-constrain_fn"></a>

#### `constrain_fn`

```python
constrain_fn: ConstrainFn[ArrayT] | None = None
```

可选的状态约束函数。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/functions.py:113`

<a id="runtimefunctions-default_p_fn"></a>

#### `default_p_fn`

```python
default_p_fn: DefaultPFn[ArrayT] | None = None
```

可选的参数默认值函数。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/functions.py:115`

<a id="runtimefunctions-flow_fn"></a>

#### `flow_fn`

```python
flow_fn: FlowFn[ArrayT] | None = None
```

可选的可变时长连续流函数。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/functions.py:117`

<a id="runtimefunctions-observe_fn"></a>

#### `observe_fn`

```python
observe_fn: ObserveFn[ArrayT] | None = None
```

只计算当前输出，不执行无关动力学、状态转移或效应。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/functions.py:119`

<a id="runtimefunctions-__init__"></a>

#### `__init__`

```python
def __init__(continuous_fn: StepFn[ArrayT], discrete_fn: DiscreteFn[ArrayT] | None = None, constrain_fn: ConstrainFn[ArrayT] | None = None, default_p_fn: DefaultPFn[ArrayT] | None = None, flow_fn: FlowFn[ArrayT] | None = None, observe_fn: ObserveFn[ArrayT] | None = None) -> None
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/functions.py`

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/functions.py:105`

<a id="stepfn"></a>

### `StepFn`

```python
class StepFn(Protocol[ArrayT])
```

连续状态和输出求值函数的调用协议。

**运算符**

| 运算符          | 方法                                  | 说明 |
| --------------- | ------------------------------------- | ---- |
| <code>()</code> | <code>&#95;&#95;call&#95;&#95;</code> | —    |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/functions.py:42`

<a id="discretefn"></a>

### `DiscreteFn`

```python
class DiscreteFn(Protocol[ArrayT])
```

执行一个离散仿真步的函数调用协议。

**运算符**

| 运算符          | 方法                                  | 说明 |
| --------------- | ------------------------------------- | ---- |
| <code>()</code> | <code>&#95;&#95;call&#95;&#95;</code> | —    |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/functions.py:55`

<a id="flowfn"></a>

### `FlowFn`

```python
class FlowFn(Protocol[ArrayT])
```

按运行时给定时长推进连续状态并保持离散状态的函数协议。

**运算符**

| 运算符          | 方法                                  | 说明 |
| --------------- | ------------------------------------- | ---- |
| <code>()</code> | <code>&#95;&#95;call&#95;&#95;</code> | —    |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/functions.py:68`

<a id="observefn"></a>

### `ObserveFn`

```python
class ObserveFn(ConstrainFn[ArrayT], Protocol[ArrayT])
```

只求当前输出的纯函数协议，输入顺序为 t/x/xd/u/p。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/functions.py:95`

<a id="constrainfn"></a>

### `ConstrainFn`

```python
class ConstrainFn(Protocol[ArrayT])
```

根据状态与其他输入计算约束后状态的调用协议。

**运算符**

| 运算符          | 方法                                  | 说明 |
| --------------- | ------------------------------------- | ---- |
| <code>()</code> | <code>&#95;&#95;call&#95;&#95;</code> | —    |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/functions.py:82`

<a id="defaultpfn"></a>

### `DefaultPFn`

```python
class DefaultPFn(Protocol[ArrayCovT])
```

返回扁平参数空间默认值的无参数调用协议。

**运算符**

| 运算符          | 方法                                  | 说明 |
| --------------- | ------------------------------------- | ---- |
| <code>()</code> | <code>&#95;&#95;call&#95;&#95;</code> | —    |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/functions.py:99`

<a id="continuousresult"></a>

### `ContinuousResult`

```python
class ContinuousResult(NamedTuple, Generic[ArrayT])
```

连续动力学调用返回的状态导数、离散状态、输出与效应。

<a id="continuousresult-xdot"></a>

#### `xdot`

```python
xdot: ArrayT
```

当前状态的时间导数。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/functions.py:19`

<a id="continuousresult-xd_next"></a>

#### `xd_next`

```python
xd_next: ArrayT
```

本步计算的下一离散状态。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/functions.py:21`

<a id="continuousresult-y"></a>

#### `y`

```python
y: ArrayT
```

当前状态与输入对应的输出。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/functions.py:23`

<a id="continuousresult-effects"></a>

#### `effects`

```python
effects: ArrayT
```

本步声明的效应值。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/functions.py:25`

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/functions.py:16`

<a id="discreteresult"></a>

### `DiscreteResult`

```python
class DiscreteResult(NamedTuple, Generic[ArrayT])
```

离散一步函数返回的下一状态、输出与效应。

<a id="discreteresult-x_next"></a>

#### `x_next`

```python
x_next: ArrayT
```

积分器推进后的连续状态。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/functions.py:32`

<a id="discreteresult-xd_next"></a>

#### `xd_next`

```python
xd_next: ArrayT
```

本步更新的离散状态。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/functions.py:34`

<a id="discreteresult-y"></a>

#### `y`

```python
y: ArrayT
```

本步输出。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/functions.py:36`

<a id="discreteresult-effects"></a>

#### `effects`

```python
effects: ArrayT
```

本步声明的效应值。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/functions.py:38`

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/functions.py:29`

<a id="casadifunctionset"></a>

### `CasadiFunctionSet`

```python
class CasadiFunctionSet(numeric: RuntimeFunctions[CasadiDMArray], sx: RuntimeFunctions[CasadiSXArray], mx: RuntimeFunctions[CasadiMXArray], continuous: ca.Function, constrain: ca.Function, discrete: ca.Function, flow: ca.Function | None = None, observe: ca.Function | None = None)
```

CasADi 数值函数与 SX/MX 符号函数的并列集合。

<a id="casadifunctionset-numeric"></a>

#### `numeric`

```python
numeric: RuntimeFunctions[CasadiDMArray]
```

接收数值型 CasADi DM 输入的函数集合。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/functions.py:127`

<a id="casadifunctionset-sx"></a>

#### `sx`

```python
sx: RuntimeFunctions[CasadiSXArray]
```

接收 CasADi SX 符号输入的函数集合。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/functions.py:129`

<a id="casadifunctionset-mx"></a>

#### `mx`

```python
mx: RuntimeFunctions[CasadiMXArray]
```

接收 CasADi MX 符号输入的函数集合。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/functions.py:131`

<a id="casadifunctionset-continuous"></a>

#### `continuous`

```python
continuous: ca.Function
```

生成的连续动力学 CasADi Function。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/functions.py:133`

<a id="casadifunctionset-constrain"></a>

#### `constrain`

```python
constrain: ca.Function
```

生成的约束 CasADi Function。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/functions.py:135`

<a id="casadifunctionset-discrete"></a>

#### `discrete`

```python
discrete: ca.Function
```

生成的一步离散更新 CasADi Function。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/functions.py:137`

<a id="casadifunctionset-flow"></a>

#### `flow`

```python
flow: ca.Function | None = None
```

可选的可变时长连续流 CasADi Function。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/functions.py:139`

<a id="casadifunctionset-observe"></a>

#### `observe`

```python
observe: ca.Function | None = None
```

可选的纯观测 CasADi Function；旧归档可缺省。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/functions.py:141`

<a id="casadifunctionset-__init__"></a>

#### `__init__`

```python
def __init__(numeric: RuntimeFunctions[CasadiDMArray], sx: RuntimeFunctions[CasadiSXArray], mx: RuntimeFunctions[CasadiMXArray], continuous: ca.Function, constrain: ca.Function, discrete: ca.Function, flow: ca.Function | None = None, observe: ca.Function | None = None) -> None
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/functions.py`

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/functions.py:123`

<a id="modeldescription"></a>

### `ModelDescription`

```python
class ModelDescription
```

从编译计划提取的路径、执行顺序、向量空间与状态配对信息。

<a id="modeldescription-name"></a>

#### `name`

```python
name: str
```

系统根名称。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:103`

<a id="modeldescription-execution_order"></a>

#### `execution_order`

```python
execution_order: tuple[str, ...]
```

运行时 Block 的拓扑执行顺序。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:105`

<a id="modeldescription-spaces"></a>

#### `spaces`

```python
spaces: Mapping[str, VariableSpaceDescription]
```

以空间名索引的变量布局描述。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:107`

<a id="modeldescription-state_pairs"></a>

#### `state_pairs`

```python
state_pairs: tuple[StatePairInfo, ...]
```

按完整路径匹配的状态存储与切空间配对。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:109`

<a id="modeldescription-from_plan"></a>

#### `from_plan`

```python
def from_plan(plan: PyCompiledPlan, *, name: str) -> ModelDescription
```

从 Rust 编译计划构造公开模型描述。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>plan</code> | <code>PyCompiledPlan</code> | <code>—</code> | Rust 编译器生成的计划。 |
| <code>name</code> | <code>str</code> | <code>—</code> | 系统根名称。 |

**返回**

| 类型                          | 说明                                 |
| ----------------------------- | ------------------------------------ |
| <code>ModelDescription</code> | 包含各向量空间布局和执行顺序的描述。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:115`

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:99`

<a id="modelinspection"></a>

### `ModelInspection`

```python
class ModelInspection
```

编译模型可检查的 IR、生成源码、资源和运行时文件视图。

<a id="modelinspection-raw_plan"></a>

#### `raw_plan`

```python
raw_plan: PyCompiledPlan
```

Rust 编译计划对象。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:223`

<a id="modelinspection-system_ir"></a>

#### `system_ir`

```python
system_ir: Mapping[str, object]
```

可读的系统 IR 数据。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:225`

<a id="modelinspection-sources"></a>

#### `sources`

```python
sources: Mapping[str, str]
```

按 backend 名称索引的生成源码。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:227`

<a id="modelinspection-assets"></a>

#### `assets`

```python
assets: Mapping[str, NDArray[np.generic]]
```

已解析的资源载荷数组。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:229`

<a id="modelinspection-runtime_files"></a>

#### `runtime_files`

```python
runtime_files: Mapping[ArtifactFile, Path] = field(default_factory=dict)
```

运行模块及布局文件；没有落盘文件时为空映射。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:231`

<a id="modelinspection-program_sources"></a>

#### `program_sources`

```python
program_sources: Mapping[str, str]
```

返回生成源码映射，与 `sources` 相同。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:252`

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:219`

<a id="variablespacedescription"></a>

### `VariableSpaceDescription`

```python
class VariableSpaceDescription
```

编译计划中一个扁平变量空间的布局摘要。

<a id="variablespacedescription-kind"></a>

#### `kind`

```python
kind: str
```

空间名称，例如 `x`、`u` 或 `p`。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:81`

<a id="variablespacedescription-total_size"></a>

#### `total_size`

```python
total_size: int
```

该空间的扁平标量总数。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:83`

<a id="variablespacedescription-infos"></a>

#### `infos`

```python
infos: tuple[VariableInfo, ...]
```

按存储顺序排列的变量元数据。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:85`

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:77`

<a id="statepairinfo"></a>

### `StatePairInfo`

```python
class StatePairInfo
```

同一状态路径的存储坐标与切空间导数元数据。

<a id="statepairinfo-storage"></a>

#### `storage`

```python
storage: VariableInfo
```

保存在 `x` 空间中的状态表示。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:93`

<a id="statepairinfo-tangent"></a>

#### `tangent`

```python
tangent: VariableInfo
```

保存在 `xdot` 空间中的导数表示。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:95`

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:89`

<a id="targetkind"></a>

### `TargetKind`

```python
class TargetKind(StrEnum)
```

模型产物使用的运行目标类别。

<a id="targetkind-python_batch"></a>

#### `PYTHON_BATCH`

```python
PYTHON_BATCH = 'python_batch'
```

共享 Python 编译模型的固定批量视图。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:170`

<a id="targetkind-python"></a>

#### `PYTHON`

```python
PYTHON = 'python'
```

由 Python 后端运行。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:172`

<a id="targetkind-native"></a>

#### `NATIVE`

```python
NATIVE = 'native'
```

由标量 native 扩展运行。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:174`

<a id="targetkind-native_batch"></a>

#### `NATIVE_BATCH`

```python
NATIVE_BATCH = 'native_batch'
```

由固定批量大小的 native 扩展运行。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:176`

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:167`

<a id="targetprovenance"></a>

### `TargetProvenance`

```python
class TargetProvenance
```

记录编译模型的目标、后端和可选缓存身份。

<a id="targetprovenance-kind"></a>

#### `kind`

```python
kind: TargetKind
```

运行目标类别。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:184`

<a id="targetprovenance-backend"></a>

#### `backend`

```python
backend: str
```

生成函数所用的数组 backend 名称。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:186`

<a id="targetprovenance-key"></a>

#### `key`

```python
key: str | None = None
```

来源 artifact 的内容键；无持久化 artifact 时为 `None`。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:188`

<a id="targetprovenance-batch_size"></a>

#### `batch_size`

```python
batch_size: int | None = None
```

批量目标的固定大小；非批量目标为 `None`。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:190`

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:180`

<a id="numericalsettings"></a>

### `NumericalSettings`

```python
class NumericalSettings
```

运行模型所使用的积分器和时间步长。

<a id="numericalsettings-dt"></a>

#### `dt`

```python
dt: float
```

离散化步长，单位为秒。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:205`

<a id="numericalsettings-integrator"></a>

#### `integrator`

```python
integrator: str
```

连续状态的积分方法名称。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:207`

<a id="numericalsettings-so3_integrator"></a>

#### `so3_integrator`

```python
so3_integrator: SO3Integrator
```

SO(3) 状态的积分方法。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:209`

<a id="numericalsettings-prune_unused"></a>

#### `prune_unused`

```python
prune_unused: bool = True
```

生成执行代码时采用的 FlyRuler 依赖裁切策略。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:211`

<a id="numericalsettings-backend_options"></a>

#### `backend_options`

```python
backend_options: dict[str, str] = field(default_factory=dict)
```

模型级后端配置，保存加载时保持设备和精度。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:213`

<a id="numericalsettings-casadi"></a>

#### `casadi`

```python
casadi: CasadiOptions = field(default_factory=CasadiOptions)
```

生成 Block 函数采用的 CasADi 表示策略。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:215`

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:201`

<a id="variableinfo"></a>

### `VariableInfo`

```python
class VariableInfo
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

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/variable.py:32`

<a id="variableview"></a>

### `VariableView`

```python
class VariableView
```

某个已编译扁平向量空间上的命名、后端感知视图。

`build` 用默认值或零填充缺失的切片并按计划顺序打包；`read` 切分扁平结果并通过后端的行主序 ABI 转换恢复声明的形状。除所选后端操作本身要求外，本类不复制后端数组。

**运算符**

| 运算符 | 方法 | 说明 |
| --- | --- | --- |
| <code>[]</code> | <code>&#95;&#95;getitem&#95;&#95;</code> | 按路径或短名称取变量元数据，等价于 <code>info</code>。 |

<a id="variableview-kind"></a>

#### `kind`

```python
kind = kind
```

变量空间类别，取自编译计划。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/variable.py:163`

<a id="variableview-total_size"></a>

#### `total_size`

```python
total_size = total_size
```

该空间的标量总数。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/variable.py:165`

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

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/variable.py:179`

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

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/variable.py:188`

<a id="variableview-infos"></a>

#### `infos`

```python
infos: tuple[VariableInfo, ...]
```

按存储顺序返回全部变量的元数据。

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>tuple[VariableInfo, ...]</code> | <code>VariableInfo</code> 元组，顺序与扁平向量一致。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/variable.py:197`

<a id="variableview-layout_rows"></a>

#### `layout_rows`

```python
def layout_rows() -> tuple[VariableInfo, ...]
```

返回带扁平切片信息的布局行，供文档表格使用。

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>VariableInfo</code> | 按存储顺序排列的 <code>VariableInfo</code> 元组；每项含名称、路径、维度、单位、 |
| <code>...</code> | 描述、默认值标记、流形、表示方式与 <code>start</code>、<code>stop</code>、<code>size</code> 切片字段。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/variable.py:205`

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

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/variable.py:214`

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

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/variable.py:228`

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

| 类型 | 说明 |
| --- | --- |
| <code>TypeError</code> | 当该空间不允许 <code>build</code> 时抛出。 |
| <code>KeyError</code> | 映射中出现未知路径、短名称或不属于当前视图的 <code>VariableInfo</code> 时抛出。 |
| <code>ValueError</code> | 当某个值无法转换为该变量的声明形状时抛出。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/variable.py:246`

<a id="variableview-read"></a>

#### `read`

**重载**

| 调用形式 | 返回类型 |
| --- | --- |
| <code>read(flat: NDArray[NumpyDTypeT], *, by: Literal['name', 'path'] = 'name')</code> | <code>dict[str, NDArray[NumpyDTypeT]]</code> |
| <code>read(flat: ArrayT, *, by: Literal['name', 'path'] = 'name')</code> | <code>dict[str, ArrayT]</code> |

把扁平向量切分为变量字典，并恢复声明的维度。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>flat</code> | <code>NDArray[NumpyDTypeT] \| ArrayT</code> | <code>—</code> | 按计划顺序排列的扁平向量。 |
| <code>by</code> | <code>Literal['name', 'path']</code> | <code>'name'</code> | 返回字典的键类型，<code>"name"</code> 用短名称，<code>"path"</code> 用完整路径， 默认为 <code>"name"</code>。 |

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>dict[str, NDArray[NumpyDTypeT]] \| dict[str, ArrayT]</code> | 短名称或完整路径到切片值的字典，多维变量已重塑回声明维度。 |

**异常**

| 类型 | 说明 |
| --- | --- |
| <code>TypeError</code> | 当该空间不允许 <code>read</code> 时抛出。 |
| <code>ValueError</code> | 当 <code>by</code> 不是 <code>"name"</code> 或 <code>"path"</code>，或扁平向量长度不符时抛出。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/variable.py:311`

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

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/variable.py:369`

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

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/variable.py:382`

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/variable.py:133`
