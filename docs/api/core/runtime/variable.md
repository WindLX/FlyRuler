# fly_ruler_core.runtime.variable

> 本页由 `docs/scripts/gen_api_reference.py` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

编译后变量空间的路径解析与扁平向量打包。

Rust 按规范存储顺序产出 `PyVariableSpacePlan.refs`，本模块把每个 ref 转换为公开的 `VariableInfo` 并保留其精确的 `start:size` 切片。因此 build 与 read 是数据搬运而不是模式推断：路径、形状、流形表示与默认值都来自编译计划。

完整路径是身份事实源，短名称只是便利写法；当计划中出现重名时，短名称会用所属者限定。未知或有歧义的输入在数值执行之前失败，不会被静默放进错误的切片。

## 公开成员

| 名称                            | 类型 | 定义位置 |
| ------------------------------- | ---- | -------- |
| [`ArrayT`](#arrayt)             | 属性 | 本页     |
| [`NumpyDTypeT`](#numpydtypet)   | 属性 | 本页     |
| [`VariableInfo`](#variableinfo) | 类   | 本页     |
| [`VariableView`](#variableview) | 类   | 本页     |

## 定义

<a id="arrayt"></a>

### `ArrayT`

```python
ArrayT = TypeVar('ArrayT')
```

任意后端数组类型。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/variable.py:25`

<a id="numpydtypet"></a>

### `NumpyDTypeT`

```python
NumpyDTypeT = TypeVar('NumpyDTypeT', bound=np.generic)
```

NumPy 标量类型变量，用于标注宿主 ndarray 的 dtype。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/variable.py:28`

<a id="variableinfo"></a>

### `VariableInfo`

```python
class VariableInfo(name: str, path: str, kind: str, dim: tuple[int, ...], unit: str, description: str, default_value: Any | None = None, manifold: ManifoldType | None = None, representation: SO3Representation | None = None)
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
| <code>default_value</code> | <code>Any \| None</code> | <code>None</code> | 默认值或外部 payload 引用，无默认值为 <code>None</code>。 |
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

<a id="variableinfo-default_value"></a>

#### `default_value`

```python
default_value: Any | None = None
```

默认值或外部 payload 引用，无默认值为 `None`。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/variable.py:66`

<a id="variableinfo-manifold"></a>

#### `manifold`

```python
manifold: ManifoldType | None = None
```

流形类型，非流形变量为 `None`。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/variable.py:69`

<a id="variableinfo-representation"></a>

#### `representation`

```python
representation: SO3Representation | None = None
```

SO3 状态的表示方式，非 SO3 变量为 `None`。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/variable.py:72`

<a id="variableinfo-__init__"></a>

#### `__init__`

```python
def __init__(name: str, path: str, kind: str, dim: tuple[int, ...], unit: str, description: str, default_value: Any | None = None, manifold: ManifoldType | None = None, representation: SO3Representation | None = None) -> None
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/variable.py`

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/variable.py:32`

<a id="variableview"></a>

### `VariableView`

```python
class VariableView(*, plan: PyVariableSpacePlan, backend: Backend[ArrayT], defaults: Mapping[str, BuildValue[ArrayT]] | None = None, buildable: bool = True, readable: bool = True)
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
def __init__(*, plan: PyVariableSpacePlan, backend: Backend[ArrayT], defaults: Mapping[str, BuildValue[ArrayT]] | None = None, buildable: bool = True, readable: bool = True)
```

按编译计划与后端构造视图。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>plan</code> | <code>PyVariableSpacePlan</code> | <code>—</code> | 变量空间计划，提供路径、切片、流形与默认值信息。 |
| <code>backend</code> | <code>Backend[ArrayT]</code> | <code>—</code> | 负责数组构造、切片与扁平化的后端实现。 |
| <code>defaults</code> | <code>Mapping[str, BuildValue[ArrayT]] \| None</code> | <code>None</code> | 按完整路径给出的默认值，<code>None</code> 表示没有默认值。 |
| <code>buildable</code> | <code>bool</code> | <code>True</code> | 是否允许 <code>build</code> 打包该空间，默认为 <code>True</code>。 |
| <code>readable</code> | <code>bool</code> | <code>True</code> | 是否允许 <code>read</code> 解析该空间，默认为 <code>True</code>。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/variable.py:93`

<a id="variableview-kind"></a>

#### `kind`

```python
kind = plan.kind
```

变量空间类别，取自编译计划。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/variable.py:111`

<a id="variableview-total_size"></a>

#### `total_size`

```python
total_size = plan.total_size
```

该空间的标量总数。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/variable.py:113`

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

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/variable.py:167`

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

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/variable.py:176`

<a id="variableview-infos"></a>

#### `infos`

```python
infos: list[VariableInfo]
```

按存储顺序返回全部变量的元数据。

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>list[VariableInfo]</code> | <code>VariableInfo</code> 列表，顺序与扁平向量一致。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/variable.py:185`

<a id="variableview-layout_rows"></a>

#### `layout_rows`

```python
def layout_rows() -> list[dict[str, Any]]
```

返回带扁平切片信息的布局行，供文档表格使用。

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>list[dict[str, Any]]</code> | 每行一个字典，包含名称、路径、维度、单位、描述、默认值、流形、 |
| <code>list[dict[str, Any]]</code> | 表示方式以及 <code>start</code>、<code>stop</code>、<code>size</code> 三个切片字段。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/variable.py:193`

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

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/variable.py:218`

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

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/variable.py:232`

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

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/variable.py:250`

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

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/variable.py:313`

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

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/variable.py:371`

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

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/variable.py:384`

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/variable.py:85`
