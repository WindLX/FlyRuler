# 记录与回读

对应主题：`std.recording`。对应示例：`packages/fly_ruler/examples/std/record.py`（同步、批量、异步三种写法和 `Loader` 回读）与 `packages/fly_ruler/examples/std/plot_demo.py`（生成可直接交给 Graph / Plot 的数据）。

记录的基本单位是一次采样：哪一步、什么时间、`x`/`y`/`u`/`p`/`effects` 各是什么。`Recorder` 按编译后的布局把数组解释成完整路径，落盘成 Parquet 加一份元数据；`Loader` 需要同一个模型，才能把列还原回路径。

## 最小可运行

<<< @/../packages/fly_ruler/examples/std/record.py#03-record-1

`Recorder(model, output_dir=...)` 绑定模型与目录；每推进一步记一次：

<<< @/../packages/fly_ruler/examples/std/record.py#03-record-2

`recorder.samples` 是内存里的样本列表，`recorder.clear()` 清空，`recorder.save("sync_data")` 落盘（`.parquet` 加同名的元数据文件）。数组一律先 `model.to_numpy(...)` 转成宿主数组，`Recorder` 不关心后端类型。

## 批量与异步

批量记录一次写入多组轨迹，`record_batch(times=..., x=..., y=..., u=..., p=..., effect=...)` 的数组形状是 `(batch, steps, dim)`：

<<< @/../packages/fly_ruler/examples/std/record.py#03-record-3

异步记录把写盘放到后台队列：`record_nowait(...)` 队列有空位就返回 `True`，满了返回 `False`，此时用 `await record(...)` 落一次同步写入；`drop_policy` 决定队列满时的行为，`pending` 给出未落盘数量：

<<< @/../packages/fly_ruler/examples/std/record.py#03-record-5

用完记得 `await async_recorder.flush()` 与 `await async_recorder.close()`，否则尾部数据可能还在队列里。

## 回读

`Loader(output_dir, filename=..., model=model)` 读回一份记录，按类别与完整路径取列：

<<< @/../packages/fly_ruler/examples/std/record.py#03-record-4

可取的内容包括 `batches`、`total_records`、`time_range`、`columns`、`timestamp`、`save_timestamp`、`compiled_model_info`、`metadata`，以及 `dataframe` 与 `get_dataframe(batch_id=...)`。列名是 `类别:完整路径[分量]`，例如 `x:Root.plant::state[0]`——同一个模型里重复的局部名靠完整路径区分，所以 `Loader` 必须拿到生成数据时的那个模型。

## 把数据交给 Graph 与 Plot

`fr-graph` 与 `fr-plot` 直接读这种记录目录。生成一份可加载的数据只要两行：

<<< @/../packages/fly_ruler/examples/std/plot_demo.py#03-record-1

`plot_demo.py` 会写出 `simulation_data.parquet` 与 `simulation_data_metadata.json`，随后用 `fr-plot serve --data-dir <目录>` 打开即可。两个工具的安装与用法见 [Graph](/guide/components/graph) 与 [Plot](/guide/components/plot)；记录目录的通用约定见[记录与回读](/guide/runtime/recording)。

## 边界与常见坑

| 现象 | 先查什么 |
| --- | --- |
| 列名对不上 | 列按完整路径生成，回读要用同一个模型；路径形如 `Root.plant::state` |
| `Loader` 取到空数据 | 检查 `filename` 是否与 `save(...)` 的名字一致，以及 `time_range` / `batch_id` 过滤是否过窄 |
| 数组类型不对 | 记录前先 `model.to_numpy(...)`；记录器写入的是宿主数组 |
| 异步记录丢尾部 | 退出前 `flush()` 并 `close()` |
| 队列满导致 `record_nowait` 一直返回 `False` | 用 `await record(...)` 同步写一次，或调大队列 / 改 `drop_policy` |
| 批量数据形状不合 | 批量数组是 `(batch, steps, dim)`；`times` 共享同一串时间戳 |
| 想直接画图却打不开数据 | 记录目录里要有 `.parquet` 与元数据文件，用 `fr-plot serve --data-dir` 指向它 |

## 这一章用到的 API

- [记录与回读](/api/std/runtime/record/index)：`Recorder`、`AsyncRecorder`、`Loader`、`RecordSample`
- [记录与回读](/guide/runtime/recording)：列名解析、批量与异步的通用约定
- [Graph](/guide/components/graph)与[Plot](/guide/components/plot)：直接加载记录目录的两个工具
- [运行与变量视图](/guide/components/core/04-run)：`model.to_numpy(...)` 与完整路径
