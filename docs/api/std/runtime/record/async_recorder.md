# fly_ruler_std.runtime.record.async_recorder

> 本页由 `docs/scripts/gen_api_reference.py` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

非阻塞异步记录器：用 asyncio 队列包装同步 `Recorder`。

取值进入队列前已规范化并复制，工作协程只把扁平 numpy 数组转交 `Recorder.record`，parquet 写入仍在线程池中执行。

## 公开成员

| 名称                              | 类型     | 定义位置 |
| --------------------------------- | -------- | -------- |
| [`DropPolicy`](#droppolicy)       | 类型别名 | 本页     |
| [`ArrayT`](#arrayt)               | 属性     | 本页     |
| [`AsyncRecorder`](#asyncrecorder) | 类       | 本页     |

## 定义

<a id="droppolicy"></a>

### `DropPolicy`

```python
type DropPolicy = Literal['raise', 'drop_newest', 'drop_oldest']
```

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/record/async_recorder.py:20`

<a id="arrayt"></a>

### `ArrayT`

```python
ArrayT = TypeVar('ArrayT')
```

后端数组类型变量。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/record/async_recorder.py:21`

<a id="asyncrecorder"></a>

### `AsyncRecorder`

```python
class AsyncRecorder(model: CompiledModel[ArrayT], output_dir: Path | str = './results', max_queue_size: int = 0, drop_policy: DropPolicy = 'raise')
```

用 asyncio 队列包装 `Recorder` 的非阻塞异步记录器。

取值进入队列前已规范化并复制，工作协程只把扁平 numpy 数组转交 `Recorder.record`，parquet 写入仍在线程池中执行。

<a id="asyncrecorder-__init__"></a>

#### `__init__`

```python
def __init__(model: CompiledModel[ArrayT], output_dir: Path | str = './results', max_queue_size: int = 0, drop_policy: DropPolicy = 'raise') -> None
```

构造异步记录器。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>model</code> | <code>CompiledModel[ArrayT]</code> | <code>—</code> | 提供变量空间布局的已编译模型。 |
| <code>output_dir</code> | <code>Path \| str</code> | <code>'./results'</code> | parquet 与元数据的输出目录，默认 <code>./results</code>。 |
| <code>max_queue_size</code> | <code>int</code> | <code>0</code> | 队列容量；0 表示无界。 |
| <code>drop_policy</code> | <code>DropPolicy</code> | <code>'raise'</code> | 队列满时的策略，<code>raise</code>、<code>drop_newest</code> 或 <code>drop_oldest</code>，默认 <code>raise</code>。 |

**异常**

| 类型 | 说明 |
| --- | --- |
| <code>ValueError</code> | <code>max_queue_size</code> 为负数或 <code>drop_policy</code> 不是允许值。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/record/async_recorder.py:48`

<a id="asyncrecorder-recorder"></a>

#### `recorder`

```python
recorder = Recorder(model, output_dir)
```

底层同步记录器。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/record/async_recorder.py:73`

<a id="asyncrecorder-drop_policy"></a>

#### `drop_policy`

```python
drop_policy = drop_policy
```

队列满时采用的丢弃策略。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/record/async_recorder.py:75`

<a id="asyncrecorder-pending"></a>

#### `pending`

```python
pending: int
```

当前队列中待处理样本的数量。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/record/async_recorder.py:84`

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

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/record/async_recorder.py:88`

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

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/record/async_recorder.py:100`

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

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/record/async_recorder.py:140`

<a id="asyncrecorder-flush"></a>

#### `flush`

```python
def flush() -> None
```

等待队列中所有样本被处理完毕。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/record/async_recorder.py:201`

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

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/record/async_recorder.py:206`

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

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/record/async_recorder.py:215`

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/record/async_recorder.py:41`
