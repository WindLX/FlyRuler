# 记录与回读

`fly_ruler_std.runtime.record` 提供了 `Recorder`（同步收集）、`AsyncRecorder`（后台线程写盘）与 `Loader`（按完整路径回读）。仿真数据以列式 **Parquet** 格式保存，并附带一份描述列名、单位与模型信息的 JSON 元数据。

```python
from fly_ruler_std.runtime.record import Loader, Recorder
```

## 记录仿真步

构造 `Recorder` 时传入编译后的 `model` 与输出目录，每步显式调用 `record(...)` 写入需要保存的数据类别：

```python
recorder = Recorder(model, output_dir="./results")
recorder.record(step=step + 1, time=(step + 1) * DT, x=x, xd=xd, y=y, u=u)
```

| 参数 | 默认值 | 说明 |
| --- | --- | --- |
| `step` | 必填 | 整数步号，写入 `step` 列 |
| `time` | 必填 | 当前步对应时间，写入 `time` 列 |
| `x`、`xd`、`y`、`u`、`p`、`effect` | `None` | 传入对应后端数组（含 CasADi `DM`、JAX 数组）或“路径 → 值”字典；仅传入的类别会被记录 |
| `batch_idx` | `0` | 批次编号，用于在同一次记录中区分多组运行 |

::: tip 批量模式记录

`Recorder`、`AsyncRecorder` 与 `Loader` 均支持直接绑定 `BatchModel`，使用 `record_batch(...)` 写入形状为 `(B, T, D)` 的批量时间序列，详见[同步、批量与异步记录](/examples/record-trajectories#批量与异步)。

:::

## 落盘保存

```python
recorder.save("hybrid_recording")
```

`save(stem)` 会在输出目录下生成两个配套文件（同名文件将被覆盖，建议每次任务使用独立目录或文件名）：

| 文件 | 用途 |
| --- | --- |
| `<stem>.parquet` | 数值信号列与 `batch`、`step`、`time` 系统列 |
| `<stem>_metadata.json` | 保存时间、记录条数、变量元数据（`spaces`）与模型摘要 |

`save` 会保留内存中的已有样本以便继续追加；若需重置内存缓冲，调用 `recorder.clear()`（不会删除磁盘上已保存的文件）。

## 按路径回读数据

使用 `Loader` 加载记录目录后，可通过 `get_x`、`get_xd`、`get_y`、`get_u`、`get_p`、`get_effect` 按完整路径取出任意信号，或用 `get_dataframe()` 获取完整的 Polars `DataFrame`：

```python
loader = Loader(recording_dir, filename="hybrid_recording")
x = loader.get_x("Root.plant::x")
frame = loader.get_dataframe()
```

六个 `get_*` 方法共享一致的查询参数：

```python
samples = loader.get_x(path="Root.plant::x", time_range=(0.0, 1.0))
```

| 参数 | 行为与返回形状 |
| --- | --- |
| `path=None` | 返回该类别全部列，形状 `(N, 总维度)` |
| `path="Root.plant::x"` | 返回指定信号，形状 `(N, 该信号维度)`（路径不存在抛 `KeyError`） |
| `index=0` | 选中多分量信号的指定分量，返回一维数组 `(N,)`（标量信号保持 `(N, 1)`） |
| `time_range=(start, end)` | 按时间闭区间筛选，不做插值或重采样 |
| `batch_id` | 仅返回指定批次的数据（默认返回全部批次） |

此外，`loader.total_records`、`loader.time_range`、`loader.batches`、`loader.columns` 与 `loader.info(kind, path)`（读取单位、描述与 `dim`）可用于快速自检记录概况。

::: details 进阶：Parquet 列名规则与旧记录兼容

- **列名格式**：Parquet 中的变量列写作 `类别:布局名称[分量]`（如 `x:plant.x[0]`），`effect` 列使用完整路径；`batch`、`step`、`time` 为系统列。
- **元数据与旧记录**：当前生成的 `_metadata.json` 已包含完整的 `spaces` 映射，构造 `Loader` 时可省略 `model` 参数；读取早期缺少 `spaces` 的旧记录时，传入匹配的 `model` 即可解析路径。
- **底层规范**：行列顺序、矩阵展平与 JSON 结构详见[记录器与 Parquet 布局](/dev/components/std/08-runtime-record)。

:::

## 下一步

- [同步、批量与异步记录](/examples/record-trajectories)：在真实脚本中对比三种记录方式
- [从记录画两条曲线](/examples/plot-record)：将 `Loader` 读回的数据直接交给 `Plot` 绘图
- [记录与回读 API](/api/std/runtime/record/)：`Recorder`、`AsyncRecorder` 与 `Loader` 完整签名
- [proto 遥测与回放](/guide/components/proto)：要把实时仿真接入控制台或视景时，从协议手册开始
