# fly_ruler_core.model.description

> 本页由 `fr-docs gen-api` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

定义后端无关的模型布局与状态/切空间配对。

## 公开成员

| 名称                                                    | 类型 | 定义位置 |
| ------------------------------------------------------- | ---- | -------- |
| [`ModelDescription`](#modeldescription)                 | 类   | 本页     |
| [`VariableInfo`](#variableinfo)                         | 类   | 本页     |
| [`VariableSpaceDescription`](#variablespacedescription) | 类   | 本页     |
| [`StatePairInfo`](#statepairinfo)                       | 类   | 本页     |
| [`EntryOptimization`](#entryoptimization)               | 类   | 本页     |
| [`OptimizationReport`](#optimizationreport)             | 类   | 本页     |
| [`RemovedBranch`](#removedbranch)                       | 类   | 本页     |

## 定义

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

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/description.py:139`

<a id="modeldescription-execution_order"></a>

#### `execution_order`

```python
execution_order: tuple[str, ...]
```

运行时 Block 的拓扑执行顺序。

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/description.py:141`

<a id="modeldescription-spaces"></a>

#### `spaces`

```python
spaces: Mapping[str, VariableSpaceDescription]
```

以空间名索引的变量布局描述。

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/description.py:143`

<a id="modeldescription-state_pairs"></a>

#### `state_pairs`

```python
state_pairs: tuple[StatePairInfo, ...]
```

按完整路径匹配的状态存储与切空间配对。

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/description.py:145`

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

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/description.py:151`

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/description.py:135`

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

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/description.py:37`

<a id="variableinfo-path"></a>

#### `path`

```python
path: str
```

变量完整路径，是唯一身份。

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/description.py:40`

<a id="variableinfo-kind"></a>

#### `kind`

```python
kind: str
```

变量空间类别，取自编译计划。

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/description.py:43`

<a id="variableinfo-dim"></a>

#### `dim`

```python
dim: tuple[int, ...]
```

声明维度，标量为单元素元组。

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/description.py:46`

<a id="variableinfo-unit"></a>

#### `unit`

```python
unit: str
```

物理单位，未知时为空字符串。

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/description.py:49`

<a id="variableinfo-description"></a>

#### `description`

```python
description: str
```

变量用途说明。

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/description.py:52`

<a id="variableinfo-start"></a>

#### `start`

```python
start: int
```

在所属扁平向量中的起始下标。

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/description.py:55`

<a id="variableinfo-size"></a>

#### `size`

```python
size: int
```

占用的标量个数。

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/description.py:58`

<a id="variableinfo-has_default"></a>

#### `has_default`

```python
has_default: bool
```

是否声明了默认值。

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/description.py:61`

<a id="variableinfo-manifold"></a>

#### `manifold`

```python
manifold: ManifoldType | None = None
```

流形类型，非流形变量为 `None`。

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/description.py:64`

<a id="variableinfo-representation"></a>

#### `representation`

```python
representation: SO3Representation | None = None
```

SO3 状态的表示方式，非 SO3 变量为 `None`。

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/description.py:67`

<a id="variableinfo-stop"></a>

#### `stop`

```python
stop: int
```

扁平向量切片的结束下标（不含）。

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/description.py:71`

<a id="variableinfo-slice"></a>

#### `slice`

```python
slice: slice
```

变量在所属扁平向量中的半开区间。

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/description.py:76`

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/description.py:21`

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

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/description.py:117`

<a id="variablespacedescription-total_size"></a>

#### `total_size`

```python
total_size: int
```

该空间的扁平标量总数。

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/description.py:119`

<a id="variablespacedescription-infos"></a>

#### `infos`

```python
infos: tuple[VariableInfo, ...]
```

按存储顺序排列的变量元数据。

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/description.py:121`

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/description.py:113`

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

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/description.py:129`

<a id="statepairinfo-tangent"></a>

#### `tangent`

```python
tangent: VariableInfo
```

保存在 `xdot` 空间中的导数表示。

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/description.py:131`

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/description.py:125`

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

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/description.py:217`

<a id="entryoptimization-total"></a>

#### `total`

```python
total: int
```

未裁切时的表达式根数量。

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/description.py:219`

<a id="entryoptimization-retained"></a>

#### `retained`

```python
retained: int
```

依赖分析后保留的表达式根数量。

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/description.py:221`

<a id="entryoptimization-__init__"></a>

#### `__init__`

```python
def __init__(entry: str, total: int, retained: int) -> None
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/description.py`

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/description.py:213`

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

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/description.py:229`

<a id="optimizationreport-removed_branches"></a>

#### `removed_branches`

```python
removed_branches: tuple[RemovedBranch, ...]
```

全部执行入口均不需要的计算；顺序按路径固定。

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/description.py:231`

<a id="optimizationreport-entries"></a>

#### `entries`

```python
entries: tuple[EntryOptimization, ...]
```

各生成入口的表达式根统计。

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/description.py:233`

<a id="optimizationreport-__init__"></a>

#### `__init__`

```python
def __init__(enabled: bool, removed_branches: tuple[RemovedBranch, ...], entries: tuple[EntryOptimization, ...]) -> None
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/description.py`

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/description.py:225`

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

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/description.py:207`

<a id="removedbranch-reason"></a>

#### `reason`

```python
reason: str
```

移除原因，不涉及代数或默认值推断。

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/description.py:209`

<a id="removedbranch-__init__"></a>

#### `__init__`

```python
def __init__(path: str, reason: str) -> None
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/description.py`

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/description.py:203`
