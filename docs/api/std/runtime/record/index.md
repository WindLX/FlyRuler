# fly_ruler_std.runtime.record

> 本页由 `fr-docs-dev gen-api` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

记录子包：同步与异步记录器、数据加载器及列布局工具。

## 公开成员

| 名称                              | 类型 | 定义位置 |
| --------------------------------- | ---- | -------- |
| [`Recorder`](#recorder)           | 类   | 本页     |
| [`AsyncRecorder`](#asyncrecorder) | 类   | 本页     |
| [`Loader`](#loader)               | 类   | 本页     |
| [`RecordSample`](#recordsample)   | 类   | 本页     |

## 定义

<a id="recorder"></a>

### `Recorder`

```python
class Recorder(model: RuntimeInstance[ArrayT] | BatchModel[ArrayT], output_dir: Path | str = './results')
```

把仿真样本规范化为扁平数组并写出 parquet 与元数据的记录器。

<a id="recorder-__init__"></a>

#### `__init__`

**重载**

| 调用形式 | 返回类型 |
| --- | --- |
| <code>&#95;&#95;init&#95;&#95;(model: BatchModel[ArrayT], output_dir: Path \| str = './results')</code> | <code>None</code> |
| <code>&#95;&#95;init&#95;&#95;(model: RuntimeInstance[ArrayT], output_dir: Path \| str = './results')</code> | <code>None</code> |

构造记录器并准备输出目录。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>model</code> | <code>BatchModel[ArrayT] \| RuntimeInstance[ArrayT]</code> | <code>—</code> | 提供单实例变量布局的标量或批量已编译模型。 |
| <code>output_dir</code> | <code>Path \| str</code> | <code>'./results'</code> | parquet 与元数据的输出目录，默认 <code>./results</code>。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/record/recorder.py:54`

<a id="recorder-model"></a>

#### `model`

```python
model = model
```

用于规范化取值与生成列名的已编译模型。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/record/recorder.py:65`

<a id="recorder-output_dir"></a>

#### `output_dir`

```python
output_dir = Path(output_dir)
```

parquet 与元数据的输出目录，构造时创建。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/record/recorder.py:67`

<a id="recorder-record"></a>

#### `record`

```python
def record(step: int, time: float, x: RecordValue = None, xd: RecordValue = None, y: RecordValue = None, u: RecordValue = None, p: RecordValue = None, effect: RecordValue = None, batch_idx: int = 0) -> None
```

记录一个仿真样本。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>step</code> | <code>int</code> | <code>—</code> | 仿真步数索引。 |
| <code>time</code> | <code>float</code> | <code>—</code> | 仿真时间，单位秒。 |
| <code>x</code> | <code>RecordValue</code> | <code>None</code> | 连续状态，支持数组、序列或路径映射；<code>None</code> 表示不记录。 |
| <code>xd</code> | <code>RecordValue</code> | <code>None</code> | 离散状态，取值形式同 <code>x</code>。 |
| <code>y</code> | <code>RecordValue</code> | <code>None</code> | 输出，取值形式同 <code>x</code>。 |
| <code>u</code> | <code>RecordValue</code> | <code>None</code> | 输入，取值形式同 <code>x</code>。 |
| <code>p</code> | <code>RecordValue</code> | <code>None</code> | 参数，取值形式同 <code>x</code>。 |
| <code>effect</code> | <code>RecordValue</code> | <code>None</code> | 效果或探测量，取值形式同 <code>x</code>。 |
| <code>batch_idx</code> | <code>int</code> | <code>0</code> | 批次索引，默认 0。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/record/recorder.py:88`

<a id="recorder-record_batch"></a>

#### `record_batch`

```python
def record_batch(times: ArrayLike, x: ArrayLike | None = None, xd: ArrayLike | None = None, y: ArrayLike | None = None, u: ArrayLike | None = None, p: ArrayLike | None = None, effect: ArrayLike | None = None) -> None
```

记录成批仿真数据。

`times` 形状为 `(steps,)` 或 `(batch, steps)`；其余数组形状为 `(batch, steps, dim)`，而 `p` 也可为 `(batch, dim)` 并在各步重复。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>times</code> | <code>ArrayLike</code> | <code>—</code> | 时间序列，形状 <code>(steps,)</code> 或 <code>(batch, steps)</code>。 |
| <code>x</code> | <code>ArrayLike \| None</code> | <code>None</code> | 连续状态，形状 <code>(batch, steps, dim)</code>。 |
| <code>xd</code> | <code>ArrayLike \| None</code> | <code>None</code> | 离散状态，形状 <code>(batch, steps, dim)</code>。 |
| <code>y</code> | <code>ArrayLike \| None</code> | <code>None</code> | 输出，形状 <code>(batch, steps, dim)</code>。 |
| <code>u</code> | <code>ArrayLike \| None</code> | <code>None</code> | 输入，形状 <code>(batch, steps, dim)</code>。 |
| <code>p</code> | <code>ArrayLike \| None</code> | <code>None</code> | 参数，形状 <code>(batch, steps, dim)</code> 或 <code>(batch, dim)</code>。 |
| <code>effect</code> | <code>ArrayLike \| None</code> | <code>None</code> | 效果或探测量，形状 <code>(batch, steps, dim)</code>。 |

**异常**

| 类型                    | 说明                                         |
| ----------------------- | -------------------------------------------- |
| <code>ValueError</code> | 数据批大小与绑定的批量模型视图不一致时抛出。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/record/recorder.py:124`

<a id="recorder-clear"></a>

#### `clear`

```python
def clear() -> None
```

清空已记录样本与活跃变量类别。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/record/recorder.py:181`

<a id="recorder-save"></a>

#### `save`

```python
def save(filename: str = 'simulation_data') -> None
```

把已记录数据写为 parquet 与 JSON 元数据。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>filename</code> | <code>str</code> | <code>'simulation_data'</code> | 输出文件名（不含扩展名），默认 <code>simulation_data</code>。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/record/recorder.py:186`

<a id="recorder-get_dataframe"></a>

#### `get_dataframe`

```python
def get_dataframe(batch_id: int | None = None) -> pl.DataFrame
```

返回当前记录的列式快照，可显式筛选batch，无需保存文件。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>batch_id</code> | <code>int \| None</code> | <code>None</code> | 可选轨迹编号，None保留全部轨迹。 |

**返回**

| 类型                      | 说明                                  |
| ------------------------- | ------------------------------------- |
| <code>pl.DataFrame</code> | 与保存Parquet相同布局的Polars数据表。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/record/recorder.py:218`

<a id="recorder-samples"></a>

#### `samples`

```python
samples: tuple[RecordSample, ...]
```

已记录样本的不可变快照。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/record/recorder.py:235`

<a id="recorder-metadata"></a>

#### `metadata`

```python
metadata: JsonObject
```

元数据字典的浅拷贝，含时间戳与编译模型信息。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/record/recorder.py:240`

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/record/recorder.py:37`

<a id="asyncrecorder"></a>

### `AsyncRecorder`

```python
class AsyncRecorder(model: RuntimeInstance[ArrayT] | BatchModel[ArrayT], output_dir: Path | str = './results', max_queue_size: int = 0, drop_policy: DropPolicy = 'raise')
```

用 asyncio 队列包装 `Recorder` 的非阻塞异步记录器。

取值进入队列前已规范化并复制，工作协程只把扁平 numpy 数组转交 `Recorder.record`，parquet 写入仍在线程池中执行。

<a id="asyncrecorder-__init__"></a>

#### `__init__`

**重载**

| 调用形式 | 返回类型 |
| --- | --- |
| <code>&#95;&#95;init&#95;&#95;(model: BatchModel[ArrayT], output_dir: Path \| str = './results', max_queue_size: int = 0, drop_policy: DropPolicy = 'raise')</code> | <code>None</code> |
| <code>&#95;&#95;init&#95;&#95;(model: RuntimeInstance[ArrayT], output_dir: Path \| str = './results', max_queue_size: int = 0, drop_policy: DropPolicy = 'raise')</code> | <code>None</code> |

构造异步记录器。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>model</code> | <code>BatchModel[ArrayT] \| RuntimeInstance[ArrayT]</code> | <code>—</code> | 提供单实例变量布局的标量或批量已编译模型。 |
| <code>output_dir</code> | <code>Path \| str</code> | <code>'./results'</code> | parquet 与元数据的输出目录，默认 <code>./results</code>。 |
| <code>max_queue_size</code> | <code>int</code> | <code>0</code> | 队列容量；0 表示无界。 |
| <code>drop_policy</code> | <code>DropPolicy</code> | <code>'raise'</code> | 队列满时的策略，<code>raise</code>、<code>drop_newest</code> 或 <code>drop_oldest</code>，默认 <code>raise</code>。 |

**异常**

| 类型 | 说明 |
| --- | --- |
| <code>ValueError</code> | <code>max_queue_size</code> 为负数或 <code>drop_policy</code> 不是允许值。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/record/async_recorder.py:70`

<a id="asyncrecorder-recorder"></a>

#### `recorder`

```python
recorder = cast(Recorder[ArrayT], Recorder(model, output_dir))
```

底层同步记录器。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/record/async_recorder.py:95`

<a id="asyncrecorder-drop_policy"></a>

#### `drop_policy`

```python
drop_policy = drop_policy
```

队列满时采用的丢弃策略。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/record/async_recorder.py:97`

<a id="asyncrecorder-pending"></a>

#### `pending`

```python
pending: int
```

当前队列中待处理样本的数量。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/record/async_recorder.py:106`

<a id="asyncrecorder-start"></a>

#### `start`

```python
def start() -> None
```

启动后台工作协程，已启动则不重复创建。

**异常**

| 类型                      | 说明           |
| ------------------------- | -------------- |
| <code>RuntimeError</code> | 记录器已关闭。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/record/async_recorder.py:110`

<a id="asyncrecorder-record"></a>

#### `record`

```python
def record(step: int, time: float, x: RecordValue = None, xd: RecordValue = None, y: RecordValue = None, u: RecordValue = None, p: RecordValue = None, effect: RecordValue = None, batch_idx: int = 0) -> None
```

把单个样本放入队列并在需要时启动工作协程。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>step</code> | <code>int</code> | <code>—</code> | 仿真步数索引。 |
| <code>time</code> | <code>float</code> | <code>—</code> | 仿真时间，单位秒。 |
| <code>x</code> | <code>RecordValue</code> | <code>None</code> | 连续状态，支持数组、序列或路径映射；<code>None</code> 表示不记录。 |
| <code>xd</code> | <code>RecordValue</code> | <code>None</code> | 离散状态，取值形式同 <code>x</code>。 |
| <code>y</code> | <code>RecordValue</code> | <code>None</code> | 输出，取值形式同 <code>x</code>。 |
| <code>u</code> | <code>RecordValue</code> | <code>None</code> | 输入，取值形式同 <code>x</code>。 |
| <code>p</code> | <code>RecordValue</code> | <code>None</code> | 参数，取值形式同 <code>x</code>。 |
| <code>effect</code> | <code>RecordValue</code> | <code>None</code> | 效果或探测量，取值形式同 <code>x</code>。 |
| <code>batch_idx</code> | <code>int</code> | <code>0</code> | 批次索引，默认 0。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/record/async_recorder.py:122`

<a id="asyncrecorder-record_nowait"></a>

#### `record_nowait`

```python
def record_nowait(*, step: int, time: float, x: RecordValue = None, xd: RecordValue = None, y: RecordValue = None, u: RecordValue = None, p: RecordValue = None, effect: RecordValue = None, batch_idx: int = 0) -> bool
```

尝试立即把单个样本放入队列，不等待队列腾出空间。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>step</code> | <code>int</code> | <code>—</code> | 仿真步数索引。 |
| <code>time</code> | <code>float</code> | <code>—</code> | 仿真时间，单位秒。 |
| <code>x</code> | <code>RecordValue</code> | <code>None</code> | 连续状态，支持数组、序列或路径映射；<code>None</code> 表示不记录。 |
| <code>xd</code> | <code>RecordValue</code> | <code>None</code> | 离散状态，取值形式同 <code>x</code>。 |
| <code>y</code> | <code>RecordValue</code> | <code>None</code> | 输出，取值形式同 <code>x</code>。 |
| <code>u</code> | <code>RecordValue</code> | <code>None</code> | 输入，取值形式同 <code>x</code>。 |
| <code>p</code> | <code>RecordValue</code> | <code>None</code> | 参数，取值形式同 <code>x</code>。 |
| <code>effect</code> | <code>RecordValue</code> | <code>None</code> | 效果或探测量，取值形式同 <code>x</code>。 |
| <code>batch_idx</code> | <code>int</code> | <code>0</code> | 批次索引，默认 0。 |

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>bool</code> | <code>True</code> 表示已入队；策略丢弃或替换旧样本时返回 <code>False</code>。 |

**异常**

| 类型                           | 说明                                  |
| ------------------------------ | ------------------------------------- |
| <code>RuntimeError</code>      | 记录器已关闭。                        |
| <code>asyncio.QueueFull</code> | 队列已满且策略为 <code>raise</code>。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/record/async_recorder.py:162`

<a id="asyncrecorder-flush"></a>

#### `flush`

```python
def flush() -> None
```

等待队列中所有样本被处理完毕。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/record/async_recorder.py:223`

<a id="asyncrecorder-save"></a>

#### `save`

```python
def save(filename: str = 'simulation_data') -> None
```

先清空队列，再在线程池中写出数据文件。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>filename</code> | <code>str</code> | <code>'simulation_data'</code> | 输出文件名（不含扩展名），默认 <code>simulation_data</code>。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/record/async_recorder.py:228`

<a id="asyncrecorder-close"></a>

#### `close`

```python
def close(*, save: bool = False, filename: str = 'simulation_data') -> None
```

关闭记录器并回收后台工作协程，重复调用无副作用。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>save</code> | <code>bool</code> | <code>False</code> | 关闭前是否写出数据文件，默认 <code>False</code>。 |
| <code>filename</code> | <code>str</code> | <code>'simulation_data'</code> | <code>save</code> 为 <code>True</code> 时使用的文件名。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/record/async_recorder.py:237`

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/record/async_recorder.py:45`

<a id="loader"></a>

### `Loader`

```python
class Loader(data_dir: Path | str, filename: str = 'simulation_data', *, model: RuntimeInstance | BatchModel | None = None)
```

读取 `Recorder` 写出的 parquet 与 JSON 元数据。

通过保存的 spaces 可独立按完整路径访问变量与元数据，支持索引、时间区间与批次过滤；旧记录可显式提供匹配的 RuntimeInstance。

```python
loader = Loader("./results_step", model=compiled_model)
x_data = loader.get_x("Root.ss::x")          # 全部步, 形状 (N, 2)
x0 = loader.get_x("Root.ss::x", index=0)      # 只取第一个元素
subset = loader.get_x(time_range=(0.0, 1.0))  # 按时间过滤
```

<a id="loader-__init__"></a>

#### `__init__`

```python
def __init__(data_dir: Path | str, filename: str = 'simulation_data', *, model: RuntimeInstance | BatchModel | None = None) -> None
```

从输出目录加载 parquet 与元数据并建立路径索引。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>data_dir</code> | <code>Path \| str</code> | <code>—</code> | 存放 parquet 与元数据的目录。 |
| <code>filename</code> | <code>str</code> | <code>'simulation_data'</code> | 数据文件名（不含扩展名），默认 <code>simulation_data</code>。 |
| <code>model</code> | <code>RuntimeInstance \| BatchModel \| None</code> | <code>None</code> | 可选匹配模型；旧记录缺少 spaces 时，路径解析需要此参数。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/record/loader.py:51`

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

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/record/loader.py:279`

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

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/record/loader.py:293`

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

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/record/loader.py:314`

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

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/record/loader.py:335`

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

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/record/loader.py:356`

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

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/record/loader.py:377`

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

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/record/loader.py:398`

<a id="loader-info"></a>

#### `info`

```python
def info(kind: RecordKind, path: str) -> VariableInfo
```

读取记录自身保存的变量元数据，不要求绑定原模型。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>kind</code> | <code>RecordKind</code> | <code>—</code> | 记录空间 x/xd/y/u/p/effect；诊断量使用单数 effect。 |
| <code>path</code> | <code>str</code> | <code>—</code> | 声明的完整公开路径，不使用短名推测身份。 |

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>VariableInfo</code> | 含逻辑 dtype、单位、说明、原始形状和扁平槽位的只读描述。 |

**异常**

| 类型                  | 说明                                               |
| --------------------- | -------------------------------------------------- |
| <code>KeyError</code> | 记录未保存该变量元数据，包括不带 spaces 的旧记录。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/record/loader.py:423`

<a id="loader-metadata"></a>

#### `metadata`

```python
metadata: JsonObject
```

从 JSON 加载的完整元数据字典。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/record/loader.py:443`

<a id="loader-columns"></a>

#### `columns`

```python
columns: list[str]
```

元数据中记录的列名列表。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/record/loader.py:448`

<a id="loader-total_records"></a>

#### `total_records`

```python
total_records: int
```

记录总数。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/record/loader.py:456`

<a id="loader-timestamp"></a>

#### `timestamp`

```python
timestamp: str | None
```

最初记录时的时间戳。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/record/loader.py:462`

<a id="loader-save_timestamp"></a>

#### `save_timestamp`

```python
save_timestamp: str | None
```

数据保存时的时间戳。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/record/loader.py:468`

<a id="loader-batches"></a>

#### `batches`

```python
batches: list[int]
```

数据中出现过的批次索引，升序排列。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/record/loader.py:474`

<a id="loader-time_range"></a>

#### `time_range`

```python
time_range: tuple[float, float]
```

数据中的最小与最大仿真时间，单位秒。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/record/loader.py:479`

<a id="loader-compiled_model_info"></a>

#### `compiled_model_info`

```python
compiled_model_info: JsonObject
```

已保存的编译模型元数据；不存在时为空字典。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/record/loader.py:487`

<a id="loader-dataframe"></a>

#### `dataframe`

```python
dataframe: pl.DataFrame
```

底层原始 Polars DataFrame。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/record/loader.py:493`

<a id="loader-model"></a>

#### `model`

```python
model: RuntimeInstance | BatchModel | None
```

用于路径解析的已编译模型。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/record/loader.py:498`

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/record/loader.py:34`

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

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/record/layout.py:33`

<a id="recordsample-step"></a>

#### `step`

```python
step: int
```

仿真步数索引。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/record/layout.py:36`

<a id="recordsample-time"></a>

#### `time`

```python
time: float
```

仿真时间，单位秒。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/record/layout.py:39`

<a id="recordsample-values"></a>

#### `values`

```python
values: Mapping[RecordKind, RecordArray]
```

变量空间类别到扁平 `float64` 数组的映射，仅含本次提供的类别。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/record/layout.py:42`

<a id="recordsample-__init__"></a>

#### `__init__`

```python
def __init__(batch_idx: int, step: int, time: float, values: Mapping[RecordKind, RecordArray]) -> None
```

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/record/layout.py`

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/record/layout.py:29`

## 签名类型说明

以下别名用于解释参数与返回值，不是本包的公开导出对象。

| 内部别名 | 类型定义 |
| --- | --- |
| <code>ArrayLike</code> | <code>type ArrayLike = np.ndarray \| CasadiArray \| JaxArray \| Sequence[float] \| Sequence[Sequence[float]] \| float \| int</code> |
| <code>DropPolicy</code> | <code>type DropPolicy = Literal['raise', 'drop_newest', 'drop_oldest']</code> |
| <code>JsonObject</code> | <code>type JsonObject = dict[str, JsonValue]</code> |
| <code>JsonValue</code> | <code>type JsonValue = str \| int \| float \| bool \| None \| list['JsonValue'] \| dict[str, 'JsonValue']</code> |
| <code>RecordArray</code> | <code>type RecordArray = NumpyArray</code> |
| <code>RecordKind</code> | <code>type RecordKind = Literal['x', 'xd', 'y', 'u', 'p', 'effect']</code> |
| <code>RecordValue</code> | <code>type RecordValue = ArrayLike \| Mapping[str, ArrayLike] \| None</code> |
