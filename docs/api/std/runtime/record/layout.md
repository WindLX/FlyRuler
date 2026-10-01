# fly_ruler_std.runtime.record.layout

> 本页由 `docs/scripts/gen_api_reference.py` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

记录样本布局与 parquet 列命名工具。

本模块把用户传入的数组或路径映射规范化为按变量空间顺序排列的扁平 `float64` 向量，并生成记录器与实时绘图共享的列名与列式数据。

## 公开成员

| 名称                                                | 类型 | 定义位置 |
| --------------------------------------------------- | ---- | -------- |
| [`ArrayT`](#arrayt)                                 | 属性 | 本页     |
| [`RecordSample`](#recordsample)                     | 类   | 本页     |
| [`normalize_record_value`](#normalize_record_value) | 函数 | 本页     |
| [`columnar_data`](#columnar_data)                   | 函数 | 本页     |
| [`column_names`](#column_names)                     | 函数 | 本页     |
| [`ordered_kinds`](#ordered_kinds)                   | 函数 | 本页     |

## 定义

<a id="arrayt"></a>

### `ArrayT`

```python
ArrayT = TypeVar('ArrayT')
```

后端数组类型变量，用于泛型记录接口。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/record/layout.py:18`

<a id="recordsample"></a>

### `RecordSample`

```python
class RecordSample(batch_idx: int, step: int, time: float, values: Mapping[RecordKind, RecordArray])
```

一次记录调用的样本，含批次、步数与各变量空间的扁平值。

<a id="recordsample-batch_idx"></a>

#### `batch_idx`

```python
batch_idx: int
```

批次索引，用于区分并行轨迹。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/record/layout.py:26`

<a id="recordsample-step"></a>

#### `step`

```python
step: int
```

仿真步数索引。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/record/layout.py:29`

<a id="recordsample-time"></a>

#### `time`

```python
time: float
```

仿真时间，单位秒。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/record/layout.py:32`

<a id="recordsample-values"></a>

#### `values`

```python
values: Mapping[RecordKind, RecordArray]
```

变量空间类别到扁平 `float64` 数组的映射，仅含本次提供的类别。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/record/layout.py:35`

<a id="recordsample-__init__"></a>

#### `__init__`

```python
def __init__(batch_idx: int, step: int, time: float, values: Mapping[RecordKind, RecordArray]) -> None
```

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/record/layout.py`

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/record/layout.py:22`

<a id="normalize_record_value"></a>

### `normalize_record_value`

```python
def normalize_record_value(model: CompiledModel[ArrayT], kind: RecordKind, value: RecordValue) -> RecordArray | None
```

把单个记录值规范化为该变量空间的扁平 `float64` 向量。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>model</code> | <code>CompiledModel[ArrayT]</code> | <code>—</code> | 提供变量空间布局与后端转换的已编译模型。 |
| <code>kind</code> | <code>RecordKind</code> | <code>—</code> | 变量空间类别，取 <code>x</code>、<code>xd</code>、<code>y</code>、<code>u</code>、<code>p</code> 或 <code>effect</code>。 |
| <code>value</code> | <code>RecordValue</code> | <code>—</code> | 用户传入的数组、序列或路径映射；<code>None</code> 表示本次不记录。 |

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>RecordArray \| None</code> | 按该空间规范顺序排列的一维 <code>float64</code> 数组；<code>value</code> 为 <code>None</code> 时返回 |
| <code>RecordArray \| None</code> | <code>None</code>。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/record/layout.py:39`

<a id="columnar_data"></a>

### `columnar_data`

```python
def columnar_data(model: CompiledModel[ArrayT], samples: Sequence[RecordSample], active_kinds: Iterable[RecordKind], cache: dict[RecordKind, list[str]]) -> dict[str, list[int] | list[float] | list[float | None]]
```

把记录样本按列组织成 parquet 表格数据。

列名形如 `{kind}:{name}`，其中 `name` 来自 `column_names`；前三列固定为 `batch`、`step` 与 `time`。某个样本缺失某类别时以 `None` 占位。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>model</code> | <code>CompiledModel[ArrayT]</code> | <code>—</code> | 提供变量空间布局与列名的已编译模型。 |
| <code>samples</code> | <code>Sequence[RecordSample]</code> | <code>—</code> | 按记录顺序排列的样本序列。 |
| <code>active_kinds</code> | <code>Iterable[RecordKind]</code> | <code>—</code> | 需要输出的变量空间类别集合。 |
| <code>cache</code> | <code>dict[RecordKind, list[str]]</code> | <code>—</code> | 类别到列名列表的缓存，避免重复展开。 |

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>dict[str, list[int] \| list[float] \| list[float \| None]]</code> | 列名到整列数据的映射，数值列元素为 <code>float</code> 或 <code>None</code>。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/record/layout.py:99`

<a id="column_names"></a>

### `column_names`

```python
def column_names(model: CompiledModel[ArrayT], kind: RecordKind, cache: dict[RecordKind, list[str]]) -> list[str]
```

返回某变量空间展开后的列名列表。

标量用变量名本身；向量与矩阵按 `name[i]` 或 `name[i,j]` 逐元素展开，效果变量按 `effect_layout` 的形状展开。结果写入 `cache` 复用。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>model</code> | <code>CompiledModel[ArrayT]</code> | <code>—</code> | 提供变量空间布局与效果布局的已编译模型。 |
| <code>kind</code> | <code>RecordKind</code> | <code>—</code> | 变量空间类别。 |
| <code>cache</code> | <code>dict[RecordKind, list[str]]</code> | <code>—</code> | 类别到列名列表的缓存。 |

**返回**

| 类型                   | 说明                           |
| ---------------------- | ------------------------------ |
| <code>list[str]</code> | 与扁平向量顺序一致的列名列表。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/record/layout.py:138`

<a id="ordered_kinds"></a>

### `ordered_kinds`

```python
def ordered_kinds(active_kinds: Iterable[RecordKind]) -> list[RecordKind]
```

按固定记录顺序筛选变量空间类别。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>active_kinds</code> | <code>Iterable[RecordKind]</code> | <code>—</code> | 候选变量空间类别。 |

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>list[RecordKind]</code> | 按 <code>x</code>、<code>xd</code>、<code>y</code>、<code>u</code>、<code>p</code>、<code>effect</code> 排序后的类别列表，仅含候选中出现 |
| <code>list[RecordKind]</code> | 的类别。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/record/layout.py:182`
