# 记录与回读

对应主题：`std.recording`。对应示例：`packages/fly_ruler/examples/std/record.py`（同步、批量、异步三种写法与 `Loader` 回读；批量写出的记录可直接交给 Graph / Plot）。

记录的基本单位是一次采样：哪一步、什么时间、`x`/`y`/`u`/`p`/`effects` 各是什么。`Recorder` 按编译后的布局把数组解释成完整路径，落盘成 Parquet 加一份元数据；`Loader` 需要同一个模型，才能把列还原回路径。

## 最小可运行

<<< @/../packages/fly_ruler/examples/std/record.py#03-record-1

`Recorder(model, output_dir=...)` 绑定模型与目录；每推进一步记一次：

<<< @/../packages/fly_ruler/examples/std/record.py#03-record-2

`recorder.samples` 是内存里的样本列表，`recorder.clear()` 清空，`recorder.save("sync_data")` 落盘（`.parquet` 加同名的元数据文件）。CasADi `DM`、JAX 设备数组与 PyTorch 张量都可以直接记录，`Recorder` 按模型后端自行转换，不需要先手工 `to_numpy`。

## 批量与异步

批量记录一次写入多组轨迹，`record_batch(times=..., x=..., y=..., u=..., p=..., effect=...)` 的数组形状是 `(batch, steps, dim)`：

<<< @/../packages/fly_ruler/examples/std/record.py#03-record-3

`Recorder`、`AsyncRecorder` 与 `Loader` 都可以直接绑定 `BatchModel`，无需额外编译同布局的标量模型。元数据保留批量模型自身的 `target="native_batch"`、`artifact_key` 与 `batch_size`。native batch 的一次运行返回 `(B,D)`，必须先按时间堆叠为 `(B,T,D)` 才能交给 `record_batch`；也可以逐轨迹调用 `record`：

```python
# batch_model 是 NativeBatchTarget 编译得到的模型；result 为一次 batch 运行的结果。
recorder = Recorder(batch_model, output_dir="results/batch")
for batch_idx in range(batch_model.batch_size):
    recorder.record(
        step=1,
        time=batch_model.dt,
        x=result.x_next[batch_idx],
        y=result.y[batch_idx],
        batch_idx=batch_idx,
    )
recorder.save("batch_data")
loader = Loader("results/batch", filename="batch_data", model=batch_model)
```

`record` 的路径映射也描述单条轨迹，例如 `x={"Root.plant::state": [1.0, 0.0]}`，不会自动广播到整个 batch。未提供的状态和参数取该模型的单实例默认值。

异步记录将采样入队，由后台协程转入底层记录器的内存。`record_nowait(...)` 立即尝试入队：默认策略在队列满时抛 `asyncio.QueueFull`，`drop_newest` 丢弃当前样本并返回 `False`，`drop_oldest` 替换最旧样本并返回 `True`；`await record(...)` 则等待队列空位。`pending` 给出队列中待处理数量：

<<< @/../packages/fly_ruler/examples/std/record.py#03-record-5

落盘使用 `await async_recorder.save(stem)`，它先等待队列处理完再写文件；用完调用 `await async_recorder.close()`。`flush()` 只排空队列，默认的 `close()` 也不保存文件。

## 回读

`Loader(output_dir, filename=..., model=model)` 读回一份记录，按类别与完整路径取列：

<<< @/../packages/fly_ruler/examples/std/record.py#03-record-4

可取的内容包括 `batches`、`total_records`、`time_range`、`columns`、`timestamp`、`save_timestamp`、`compiled_model_info`、`metadata`，以及 `dataframe` 与 `get_dataframe(batch_id=...)`。列名是 `类别:布局名称[分量]`，例如 `x:plant.state[0]`，布局名称可能是模型路径的简写——同一个模型里重复的局部名靠完整路径区分，所以 `Loader` 必须拿到生成数据时的那个模型。

## 把数据交给 Graph 与 Plot

`fr-graph` 与 `fr-plot` 直接读这种记录目录：Parquet 与同 stem 的 `_metadata.json` 保持成对，Plot 可递归发现目录中的记录，批量写出的记录不需要转换就能打开。`record.py` 的批量写法落盘为 `batch_data.parquet` 与 `batch_data_metadata.json`：

```bash
fr-plot serve --data-dir <记录目录>
```

两个工具的安装与用法见 [Graph](/guide/components/graph) 与 [Plot](/guide/components/plot)；记录目录的通用约定见[记录与回读](/guide/runtime/recording)。需要直接分析或集成文件时，参阅开发者手册的[记录器与 Parquet 布局](/dev/components/std/08-runtime-record)，其中详细说明行列结构、batch、矩阵分量和 JSON 元数据。

## 边界与常见坑

| 现象 | 先查什么 |
| --- | --- |
| 列名对不上 | 列名可能是布局简写，回读使用匹配模型与完整路径，例如 `Root.plant::state` |
| `Loader` 取到空数据 | 检查 `filename` 是否与 `save(...)` 的名字一致，以及 `time_range` / `batch_id` 过滤是否过窄 |
| 数组类型不对 | 传入的值应来自同一模型的后端；`DM`、JAX 数组与 PyTorch 张量本身都可直接记录 |
| 异步记录丢尾部 | 退出前 `await save(stem)` 再 `await close()` |
| 队列满或丢样本 | 用 `await record(...)` 等待空位，或调整容量与 `drop_policy` |
| 批量数据形状不合 | 批量数组是 `(batch, steps, dim)`；`times` 可共享 `(steps,)` 时间戳，也可使用 `(batch, steps)` |
| 想直接画图却打不开数据 | 记录目录里要有 `.parquet` 与元数据文件，用 `fr-plot serve --data-dir` 指向它 |

## 这一章用到的 API

- [记录与回读](/api/std/runtime/record/index)：`Recorder`、`AsyncRecorder`、`Loader`、`RecordSample`
- [记录与回读](/guide/runtime/recording)：列名解析、批量与异步的通用约定
- [Graph](/guide/components/graph)与[Plot](/guide/components/plot)：直接加载记录目录的两个工具
- [运行与变量视图](/guide/components/core/04-run)：`model.to_numpy(...)` 与完整路径
