# fly_ruler_core.model.layout

> 本页由 `fr-docs-dev gen-api` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

定义后端无关的模型布局与状态/切空间配对。

## 公开成员

| 名称                                          | 类型 | 定义位置 |
| --------------------------------------------- | ---- | -------- |
| [`ModelLayout`](#modellayout)                 | 类   | 本页     |
| [`VariableInfo`](#variableinfo)               | 类   | 本页     |
| [`VariableSpaceLayout`](#variablespacelayout) | 类   | 本页     |
| [`StatePairInfo`](#statepairinfo)             | 类   | 本页     |

## 定义

<a id="modellayout"></a>

### `ModelLayout`

```python
class ModelLayout
```

从编译计划提取的路径、执行顺序、向量空间与状态配对信息。

<a id="modellayout-name"></a>

#### `name`

```python
name: str
```

系统根名称。

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/layout.py:151`

<a id="modellayout-execution_order"></a>

#### `execution_order`

```python
execution_order: tuple[str, ...]
```

运行时 Block 的拓扑执行顺序。

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/layout.py:153`

<a id="modellayout-spaces"></a>

#### `spaces`

```python
spaces: Mapping[str, VariableSpaceLayout]
```

以空间名索引的变量布局描述。

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/layout.py:155`

<a id="modellayout-state_pairs"></a>

#### `state_pairs`

```python
state_pairs: tuple[StatePairInfo, ...]
```

按完整路径匹配的状态存储与切空间配对。

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/layout.py:157`

<a id="modellayout-from_plan"></a>

#### `from_plan`

```python
def from_plan(plan: PyCompiledPlan, *, name: str) -> ModelLayout
```

从 Rust 编译计划构造公开模型描述。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>plan</code> | <code>PyCompiledPlan</code> | <code>—</code> | Rust 编译器生成的计划。 |
| <code>name</code> | <code>str</code> | <code>—</code> | 系统根名称。 |

**返回**

| 类型                     | 说明                                 |
| ------------------------ | ------------------------------------ |
| <code>ModelLayout</code> | 包含各向量空间布局和执行顺序的描述。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/layout.py:164`

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/layout.py:147`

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
| <code>has_default</code> | <code>bool</code> | <code>—</code> | 是否声明了默认值；数值由模型 initialization 解析。 |
| <code>manifold</code> | <code>ManifoldType \| None</code> | <code>None</code> | 流形类型，非流形变量为 <code>None</code>。 |
| <code>representation</code> | <code>SO3Representation \| None</code> | <code>None</code> | SO3 状态的表示方式，非 SO3 变量为 <code>None</code>。 |
| <code>dtype</code> | <code>DType</code> | <code>'Float'</code> | Float/Bool 逻辑类型；不是目标的数值存储精度。 |

<a id="variableinfo-name"></a>

#### `name`

```python
name: str
```

变量短名称，重名时由所属路径限定。

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/layout.py:44`

<a id="variableinfo-path"></a>

#### `path`

```python
path: str
```

变量完整路径，是唯一身份。

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/layout.py:47`

<a id="variableinfo-kind"></a>

#### `kind`

```python
kind: str
```

变量空间类别，取自编译计划。

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/layout.py:50`

<a id="variableinfo-dim"></a>

#### `dim`

```python
dim: tuple[int, ...]
```

声明维度，标量为单元素元组。

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/layout.py:53`

<a id="variableinfo-unit"></a>

#### `unit`

```python
unit: str
```

物理单位，未知时为空字符串。

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/layout.py:56`

<a id="variableinfo-description"></a>

#### `description`

```python
description: str
```

变量用途说明。

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/layout.py:59`

<a id="variableinfo-start"></a>

#### `start`

```python
start: int
```

在所属扁平向量中的起始下标。

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/layout.py:62`

<a id="variableinfo-size"></a>

#### `size`

```python
size: int
```

占用的标量个数。

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/layout.py:65`

<a id="variableinfo-has_default"></a>

#### `has_default`

```python
has_default: bool
```

是否声明了默认值。

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/layout.py:68`

<a id="variableinfo-manifold"></a>

#### `manifold`

```python
manifold: ManifoldType | None = None
```

流形类型，非流形变量为 `None`。

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/layout.py:71`

<a id="variableinfo-representation"></a>

#### `representation`

```python
representation: SO3Representation | None = None
```

SO3 状态的表示方式，非 SO3 变量为 `None`。

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/layout.py:74`

<a id="variableinfo-dtype"></a>

#### `dtype`

```python
dtype: DType = 'Float'
```

声明或表达式的逻辑类型；混合诊断缓冲区仍使用目标约定的浮点存储。

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/layout.py:77`

<a id="variableinfo-stop"></a>

#### `stop`

```python
stop: int
```

扁平向量切片的结束下标（不含）。

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/layout.py:81`

<a id="variableinfo-slice"></a>

#### `slice`

```python
slice: slice
```

变量在所属扁平向量中的半开区间。

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/layout.py:86`

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/layout.py:27`

<a id="variablespacelayout"></a>

### `VariableSpaceLayout`

```python
class VariableSpaceLayout
```

编译计划中一个扁平变量空间的布局摘要。

<a id="variablespacelayout-kind"></a>

#### `kind`

```python
kind: str
```

空间名称，例如 `x`、`u` 或 `p`。

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/layout.py:129`

<a id="variablespacelayout-total_size"></a>

#### `total_size`

```python
total_size: int
```

该空间的扁平标量总数。

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/layout.py:131`

<a id="variablespacelayout-infos"></a>

#### `infos`

```python
infos: tuple[VariableInfo, ...]
```

按存储顺序排列的变量元数据。

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/layout.py:133`

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/layout.py:125`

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

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/layout.py:141`

<a id="statepairinfo-tangent"></a>

#### `tangent`

```python
tangent: VariableInfo
```

保存在 `xdot` 空间中的导数表示。

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/layout.py:143`

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/layout.py:137`
