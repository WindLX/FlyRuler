# fly_ruler_std.runtime.record.recorder

> 本页由 `docs/scripts/gen_api_reference.py` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

同步记录器：把仿真样本规范化为扁平数组并写出 parquet 与元数据。

公开接口接受 numpy 数组、Python 序列或路径映射，记录器在边界处统一规范化，内部只保存扁平 `np.ndarray`；parquet 保存与实时绘图共用同一套列布局。

## 公开成员

| 名称                    | 类型 | 定义位置 |
| ----------------------- | ---- | -------- |
| [`ArrayT`](#arrayt)     | 属性 | 本页     |
| [`Recorder`](#recorder) | 类   | 本页     |

## 定义

<a id="arrayt"></a>

### `ArrayT`

```python
ArrayT = TypeVar('ArrayT')
```

后端数组类型变量。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/record/recorder.py:25`

<a id="recorder"></a>

### `Recorder`

```python
class Recorder(model: CompiledModel[ArrayT], output_dir: Path | str = './results')
```

把仿真样本规范化为扁平数组并写出 parquet 与元数据的记录器。

<a id="recorder-__init__"></a>

#### `__init__`

```python
def __init__(model: CompiledModel[ArrayT], output_dir: Path | str = './results') -> None
```

构造记录器并准备输出目录。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>model</code> | <code>CompiledModel[ArrayT]</code> | <code>—</code> | 提供变量空间布局的已编译模型。 |
| <code>output_dir</code> | <code>Path \| str</code> | <code>'./results'</code> | parquet 与元数据的输出目录，默认 <code>./results</code>。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/record/recorder.py:32`

<a id="recorder-model"></a>

#### `model`

```python
model = model
```

用于规范化取值与生成列名的已编译模型。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/record/recorder.py:43`

<a id="recorder-output_dir"></a>

#### `output_dir`

```python
output_dir = Path(output_dir)
```

parquet 与元数据的输出目录，构造时创建。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/record/recorder.py:45`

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

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/record/recorder.py:60`

<a id="recorder-record_batch"></a>

#### `record_batch`

```python
def record_batch(times: np.ndarray, x: np.ndarray | None = None, xd: np.ndarray | None = None, y: np.ndarray | None = None, u: np.ndarray | None = None, p: np.ndarray | None = None, effect: np.ndarray | None = None) -> None
```

记录成批仿真数据。

`times` 形状为 `(steps,)` 或 `(batch, steps)`；其余数组形状为 `(batch, steps, dim)`，而 `p` 也可为 `(batch, dim)` 并在各步重复。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>times</code> | <code>np.ndarray</code> | <code>—</code> | 时间序列，形状 <code>(steps,)</code> 或 <code>(batch, steps)</code>。 |
| <code>x</code> | <code>np.ndarray \| None</code> | <code>None</code> | 连续状态，形状 <code>(batch, steps, dim)</code>。 |
| <code>xd</code> | <code>np.ndarray \| None</code> | <code>None</code> | 离散状态，形状 <code>(batch, steps, dim)</code>。 |
| <code>y</code> | <code>np.ndarray \| None</code> | <code>None</code> | 输出，形状 <code>(batch, steps, dim)</code>。 |
| <code>u</code> | <code>np.ndarray \| None</code> | <code>None</code> | 输入，形状 <code>(batch, steps, dim)</code>。 |
| <code>p</code> | <code>np.ndarray \| None</code> | <code>None</code> | 参数，形状 <code>(batch, steps, dim)</code> 或 <code>(batch, dim)</code>。 |
| <code>effect</code> | <code>np.ndarray \| None</code> | <code>None</code> | 效果或探测量，形状 <code>(batch, steps, dim)</code>。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/record/recorder.py:96`

<a id="recorder-clear"></a>

#### `clear`

```python
def clear() -> None
```

清空已记录样本与活跃变量类别。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/record/recorder.py:141`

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

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/record/recorder.py:146`

<a id="recorder-samples"></a>

#### `samples`

```python
samples: tuple[RecordSample, ...]
```

已记录样本的不可变快照。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/record/recorder.py:179`

<a id="recorder-metadata"></a>

#### `metadata`

```python
metadata: JsonObject
```

元数据字典的浅拷贝，含时间戳与编译模型信息。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/record/recorder.py:184`

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/record/recorder.py:29`
