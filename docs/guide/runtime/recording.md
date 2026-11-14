# 记录与回读

`fly_ruler_std.runtime` 里的 `Recorder` 把每次推进后的数组写进内存，`save` 把它落成 Parquet 加一份 JSON 说明；`Loader` 再从同一目录读回来，按完整路径取出任意信号。读完这页你会知道该记录哪些量、`record` 与 `get_*` 的每个参数是什么意思，以及文件里到底存了什么。

```python
from fly_ruler_std.runtime.record import Loader, Recorder
```

## 记录

```python
recorder = Recorder(model, output_dir="./results")
recorder.record(step=step + 1, time=(step + 1) * DT, x=x, xd=xd, y=y, u=u)
```

`Recorder` 需要编译好的 `model`，用它的布局把数组解释成列；`output_dir` 会在构造时创建。

`record` 的参数：

| 参数 | 默认值 | 说明 |
| --- | --- | --- |
| `step` | 必填 | 整数步号，原样写入 `step` 列 |
| `time` | 必填 | 这一行对应的时间，原样写入 `time` 列 |
| `x`、`xd`、`y`、`u`、`p`、`effect` | `None` | 对应类别的数据，可以传 NumPy 数组、数值序列或"路径 → 值"的映射 |
| `batch_idx` | `0` | 批次号，用于在同一文件里区分多次运行 |

只有你显式传入的类别会被记录：没传 `p` 的文件里就没有参数列，不存在"替你补零"的情况。后端数组可以直接记录：CasADi `DM`、JAX 设备数组都能原样传入，记录器会自行转成宿主数组。

`Recorder`、`AsyncRecorder` 与 `Loader` 也可直接绑定 `BatchModel`。批量时间序列用 `record_batch(...)` 写入，数组形状为 `(B,T,D)`；一次 native batch 求值的 `(B,D)` 结果应先沿时间堆叠，或按轨迹逐次调用 `record`。具体写法见[批量与异步](/guide/components/std/03-record#批量与异步)。

## 落盘

```python
recorder.save("hybrid_recording")
```

`save` 写出两个文件，缺一不可：

| 文件                   | 内容                                           |
| ---------------------- | ---------------------------------------------- |
| `<stem>.parquet`       | 数值列与 `batch`、`step`、`time` 三个系统列    |
| `<stem>_metadata.json` | 保存时间、记录条数、列清单，以及编译模型的描述 |

`save` 不推进状态，也不清空内存；同名文件会被直接覆盖，所以每次任务最好给一个专属目录。没有任何样本时 `save` 只打印提示并返回，不会生成一个空的"成功文件"。`clear()` 清掉内存样本与已记录的类别，不会删除已经落盘的 Parquet。

## 回读

```python
loader = Loader(recording_dir, filename="hybrid_recording", model=model)
x = loader.get_x("Root.plant::x")
frame = loader.get_dataframe()
```

`Loader(data_dir, filename="simulation_data", *, model=None)`：filename 是不带扩展名的 stem。当前记录的 spaces 保存显示名与完整路径的对应关系，model 可省略；旧记录缺少 spaces 时，按路径回读仍需传入匹配模型。文件缺失或 JSON、Parquet 损坏时，错误直接来自对应的读取边界，不会伪装成"没有数据"。

`get_x`、`get_xd`、`get_y`、`get_u`、`get_p`、`get_effect` 的参数完全一致：

```python
samples = loader.get_x(path="Root.plant::x", time_range=(0.0, 1.0))
```

| 参数 | 语义与返回形状 |
| --- | --- |
| `path=None` | 该类别全部列，`(N, 总维度)`；没有记录过该类别时为 `(N, 0)` |
| `path="Root.plant::x"` | 单个信号，`(N, 该信号维度)`；路径不存在抛 `KeyError` |
| `index=None` | 保留二维形状 |
| `index=0` 且路径是多分量 | 选中一个分量，返回 `(N,)`；越界抛 `IndexError` |
| `index=0` 且路径是标量 | 现行实现忽略 `index`，仍是 `(N, 1)` |
| `index` 且 `path=None` | 按类别拼接数组的列索引 |
| `time_range=(start, end)` | 时间闭区间筛选，不插值、不重采样 |
| `batch_id` | 只取指定批次，默认取全部 |

`get_dataframe(batch_id=None)` 返回 Polars `DataFrame`，包含 `batch`、`step`、`time` 与所有记录列；`total_records`、`time_range`、`batches`、`columns`、`metadata` 等属性可以直接查看文件概况。

## 列名与路径

Parquet 里的变量列写作 `类别:布局名称[分量]`，例如 `x:plant.x[0]`；名称可能是模型布局简写，effect 则使用完整路径。`batch`、`step`、`time` 是系统列，不进入变量树。回读时优先使用完整路径：局部短名只在当前模型里解析唯一时可用，重名的局部名必须写全。

文件的行列顺序、矩阵展开、缺失值、batch 组织与 JSON 字段见[记录器与 Parquet 布局](/dev/components/std/08-runtime-record)。其中 compiled_model 是执行摘要，spaces 保存完整的 VariableInfo；Loader.info(kind, path) 可读取单位、说明、dim 和逻辑 dtype。没有 spaces 的旧记录仍需匹配模型解析路径。

## 一个完整的往返

<<< @/../packages/fly_ruler/examples/mainline/hybrid_system.py#load

示例先保存再立刻读回，并用与推进阶段相同的解析值校验状态、输出与时间列，这样一次运行就同时覆盖了写入布局、列名解析、路径映射和数据类型四个边界。

## 常见问题

| 现象 | 检查什么 |
| --- | --- |
| `FileNotFoundError` | 目录是否正确、是否已经 `save`、stem 是否写成了不带扩展名的名字 |
| `KeyError` | 路径是否在该模型里存在、记录时是否传了对应类别 |
| 维度与预期不符 | 声明维度、记录时的数组形状、是否用了 `index` 降维 |
| 时间列与状态错位 | 记录的是步前还是步后、是否写入了初始状态行 |
| `TypeError` | 传入的值无法按该模型的布局解释；确认数组来自同一模型的后端 |

## 相关页面

- [混合状态与输出时序](../concepts/state-timing.md)：决定记录步前还是步后的那条规则
- [混合系统实作](../tutorials/hybrid-system.md)：记录与回读所在的完整流程
- [API 参考](../../api/std/runtime/record/index.md)：`Recorder`、`Loader` 的完整签名
