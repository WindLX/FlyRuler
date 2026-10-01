# fly_ruler_std.runtime.record.loader

> 本页由 `docs/scripts/gen_api_reference.py` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

仿真数据加载器：读取 `Recorder` 写出的 parquet 与 JSON 元数据。

配合 `CompiledModel` 可按完整信号路径访问各变量空间，并支持索引、时间区间与批次过滤。

## 公开成员

| 名称                | 类型 | 定义位置 |
| ------------------- | ---- | -------- |
| [`Loader`](#loader) | 类   | 本页     |

## 定义

<a id="loader"></a>

### `Loader`

```python
class Loader(data_dir: Path | str, filename: str = 'simulation_data', *, model: CompiledModel)
```

读取 `Recorder` 写出的 parquet 与 JSON 元数据。

配合 `CompiledModel` 可按完整信号路径访问各变量空间，并支持索引、时间区间与批次过滤。

```python
loader = Loader("./results_step", model=compiled_model)
x_data = loader.get_x("Root.ss::x")          # 全部步, 形状 (N, 2)
x0 = loader.get_x("Root.ss::x", index=0)      # 只取第一个元素
subset = loader.get_x(time_range=(0.0, 1.0))  # 按时间过滤
```

<a id="loader-__init__"></a>

#### `__init__`

```python
def __init__(data_dir: Path | str, filename: str = 'simulation_data', *, model: CompiledModel)
```

从输出目录加载 parquet 与元数据并建立路径索引。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>data_dir</code> | <code>Path \| str</code> | <code>—</code> | 存放 parquet 与元数据的目录。 |
| <code>filename</code> | <code>str</code> | <code>'simulation_data'</code> | 数据文件名（不含扩展名），默认 <code>simulation_data</code>。 |
| <code>model</code> | <code>CompiledModel</code> | <code>—</code> | 用于路径解析与形状查询的已编译模型。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/record/loader.py:45`

<a id="loader-get_dataframe"></a>

#### `get_dataframe`

```python
def get_dataframe(batch_id: int | None = None) -> pl.DataFrame
```

返回底层数据表，可按批次过滤。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>batch_id</code> | <code>int \| None</code> | <code>None</code> | 批次索引；<code>None</code> 表示不按批次过滤。 |

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>pl.DataFrame</code> | 与 <code>Recorder</code> 相同列布局的 Polars DataFrame。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/record/loader.py:246`

<a id="loader-get_x"></a>

#### `get_x`

```python
def get_x(path: str | None = None, index: int | None = None, time_range: tuple[float, float] | None = None, *, batch_id: int | None = None) -> np.ndarray
```

取连续状态数据。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>path</code> | <code>str \| None</code> | <code>None</code> | 完整信号路径；<code>None</code> 表示该空间的全部列。 |
| <code>index</code> | <code>int \| None</code> | <code>None</code> | 非标量信号最后一维的索引；标量信号忽略。 |
| <code>time_range</code> | <code>tuple[float, float] \| None</code> | <code>None</code> | <code>(起, 止)</code> 时间区间，闭区间，单位秒。 |
| <code>batch_id</code> | <code>int \| None</code> | <code>None</code> | 批次索引；<code>None</code> 表示不按批次过滤。 |

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>np.ndarray</code> | 形状 <code>(记录数, 维度)</code> 的数组；对标量信号使用 <code>index</code> 时为一维。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/record/loader.py:260`

<a id="loader-get_xd"></a>

#### `get_xd`

```python
def get_xd(path: str | None = None, index: int | None = None, time_range: tuple[float, float] | None = None, *, batch_id: int | None = None) -> np.ndarray
```

取离散状态数据。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>path</code> | <code>str \| None</code> | <code>None</code> | 完整信号路径；<code>None</code> 表示该空间的全部列。 |
| <code>index</code> | <code>int \| None</code> | <code>None</code> | 非标量信号最后一维的索引；标量信号忽略。 |
| <code>time_range</code> | <code>tuple[float, float] \| None</code> | <code>None</code> | <code>(起, 止)</code> 时间区间，闭区间，单位秒。 |
| <code>batch_id</code> | <code>int \| None</code> | <code>None</code> | 批次索引；<code>None</code> 表示不按批次过滤。 |

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>np.ndarray</code> | 形状 <code>(记录数, 维度)</code> 的数组；对标量信号使用 <code>index</code> 时为一维。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/record/loader.py:281`

<a id="loader-get_y"></a>

#### `get_y`

```python
def get_y(path: str | None = None, index: int | None = None, time_range: tuple[float, float] | None = None, *, batch_id: int | None = None) -> np.ndarray
```

取输出数据。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>path</code> | <code>str \| None</code> | <code>None</code> | 完整信号路径；<code>None</code> 表示该空间的全部列。 |
| <code>index</code> | <code>int \| None</code> | <code>None</code> | 非标量信号最后一维的索引；标量信号忽略。 |
| <code>time_range</code> | <code>tuple[float, float] \| None</code> | <code>None</code> | <code>(起, 止)</code> 时间区间，闭区间，单位秒。 |
| <code>batch_id</code> | <code>int \| None</code> | <code>None</code> | 批次索引；<code>None</code> 表示不按批次过滤。 |

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>np.ndarray</code> | 形状 <code>(记录数, 维度)</code> 的数组；对标量信号使用 <code>index</code> 时为一维。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/record/loader.py:302`

<a id="loader-get_u"></a>

#### `get_u`

```python
def get_u(path: str | None = None, index: int | None = None, time_range: tuple[float, float] | None = None, *, batch_id: int | None = None) -> np.ndarray
```

取输入数据。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>path</code> | <code>str \| None</code> | <code>None</code> | 完整信号路径；<code>None</code> 表示该空间的全部列。 |
| <code>index</code> | <code>int \| None</code> | <code>None</code> | 非标量信号最后一维的索引；标量信号忽略。 |
| <code>time_range</code> | <code>tuple[float, float] \| None</code> | <code>None</code> | <code>(起, 止)</code> 时间区间，闭区间，单位秒。 |
| <code>batch_id</code> | <code>int \| None</code> | <code>None</code> | 批次索引；<code>None</code> 表示不按批次过滤。 |

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>np.ndarray</code> | 形状 <code>(记录数, 维度)</code> 的数组；对标量信号使用 <code>index</code> 时为一维。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/record/loader.py:323`

<a id="loader-get_p"></a>

#### `get_p`

```python
def get_p(path: str | None = None, index: int | None = None, time_range: tuple[float, float] | None = None, *, batch_id: int | None = None) -> np.ndarray
```

取参数数据。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>path</code> | <code>str \| None</code> | <code>None</code> | 完整信号路径；<code>None</code> 表示该空间的全部列。 |
| <code>index</code> | <code>int \| None</code> | <code>None</code> | 非标量信号最后一维的索引；标量信号忽略。 |
| <code>time_range</code> | <code>tuple[float, float] \| None</code> | <code>None</code> | <code>(起, 止)</code> 时间区间，闭区间，单位秒。 |
| <code>batch_id</code> | <code>int \| None</code> | <code>None</code> | 批次索引；<code>None</code> 表示不按批次过滤。 |

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>np.ndarray</code> | 形状 <code>(记录数, 维度)</code> 的数组；对标量信号使用 <code>index</code> 时为一维。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/record/loader.py:344`

<a id="loader-get_effect"></a>

#### `get_effect`

```python
def get_effect(path: str | None = None, index: int | None = None, time_range: tuple[float, float] | None = None, *, batch_id: int | None = None) -> np.ndarray
```

取效果或探测数据。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>path</code> | <code>str \| None</code> | <code>None</code> | 完整信号路径；<code>None</code> 表示该空间的全部列。 |
| <code>index</code> | <code>int \| None</code> | <code>None</code> | 非标量信号最后一维的索引；标量信号忽略。 |
| <code>time_range</code> | <code>tuple[float, float] \| None</code> | <code>None</code> | <code>(起, 止)</code> 时间区间，闭区间，单位秒。 |
| <code>batch_id</code> | <code>int \| None</code> | <code>None</code> | 批次索引；<code>None</code> 表示不按批次过滤。 |

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>np.ndarray</code> | 形状 <code>(记录数, 维度)</code> 的数组；对标量信号使用 <code>index</code> 时为一维。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/record/loader.py:365`

<a id="loader-metadata"></a>

#### `metadata`

```python
metadata: JsonObject
```

从 JSON 加载的完整元数据字典。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/record/loader.py:391`

<a id="loader-columns"></a>

#### `columns`

```python
columns: list[str]
```

元数据中记录的列名列表。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/record/loader.py:396`

<a id="loader-total_records"></a>

#### `total_records`

```python
total_records: int
```

记录总数。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/record/loader.py:404`

<a id="loader-timestamp"></a>

#### `timestamp`

```python
timestamp: str | None
```

最初记录时的时间戳。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/record/loader.py:410`

<a id="loader-save_timestamp"></a>

#### `save_timestamp`

```python
save_timestamp: str | None
```

数据保存时的时间戳。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/record/loader.py:416`

<a id="loader-batches"></a>

#### `batches`

```python
batches: list[int]
```

数据中出现过的批次索引，升序排列。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/record/loader.py:422`

<a id="loader-time_range"></a>

#### `time_range`

```python
time_range: tuple[float, float]
```

数据中的最小与最大仿真时间，单位秒。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/record/loader.py:427`

<a id="loader-compiled_model_info"></a>

#### `compiled_model_info`

```python
compiled_model_info: JsonObject
```

已保存的编译模型元数据；不存在时为空字典。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/record/loader.py:435`

<a id="loader-dataframe"></a>

#### `dataframe`

```python
dataframe: pl.DataFrame
```

底层原始 Polars DataFrame。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/record/loader.py:441`

<a id="loader-model"></a>

#### `model`

```python
model: CompiledModel | None
```

用于路径解析的已编译模型。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/record/loader.py:446`

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/record/loader.py:28`
