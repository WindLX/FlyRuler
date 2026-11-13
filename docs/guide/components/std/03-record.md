# 记录与回读

`fly_ruler_std.runtime` 将仿真数组记录为 Parquet，再用 `Loader` 按路径回读。可执行示例 `packages/fly_ruler/examples/std/record.py` 覆盖同步、批量和异步记录；批量记录也可直接交给 Plot。

记录的基本单位是一次采样：哪一步、什么时间、`x`/`y`/`u`/`p`/`effects` 各是什么。`Recorder` 按编译后的布局把数组解释成完整路径，落盘成 Parquet 加一份元数据；JSON 中的 spaces 保存变量身份与元数据，Loader 可以不绑定模型按完整路径回读。

## 最小可运行

<<< @/../packages/fly_ruler/examples/std/record.py#03-record-1

`Recorder(model, output_dir=...)` 绑定模型与目录；每推进一步记一次：

<<< @/../packages/fly_ruler/examples/std/record.py#03-record-2

`recorder.samples` 是内存里的样本列表，`recorder.clear()` 清空，`recorder.save("sync_data")` 落盘（`.parquet` 加同名的元数据文件）。CasADi `DM`、JAX 设备数组都可以直接记录，`Recorder` 按模型后端自行转换，不需要先手工 `to_numpy`。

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

`Loader(output_dir, filename=...)` 读回一份记录，按类别与完整路径取列：

<<< @/../packages/fly_ruler/examples/std/record.py#03-record-4

可取的内容包括 `batches`、`total_records`、`time_range`、`columns`、`timestamp`、`save_timestamp`、`compiled_model_info`、`metadata`，以及 `dataframe` 与 `get_dataframe(batch_id=...)`。列名是 `类别:布局名称[分量]`，例如 `x:plant.state[0]`，布局名称可能是模型路径的简写——同一个模型里重复的局部名靠完整路径区分，这些显示名与完整路径的对应关系保存在 spaces 中；旧记录缺少 spaces 时，路径解析仍需显式提供匹配的 model。

读取诊断说明不需要恢复执行环境：

```python
loader = Loader(sync_dir, filename="sync_data")
info = loader.info("effect", "Root.plant::energy")
print(info.unit, info.description, info.dim, info.dtype)
```

`info` 返回记录保存的 VariableInfo，path 使用完整公开路径；缺少元数据时抛 KeyError。`get_effect(path)` 等数值接口仍返回 `(N, D)`，矩阵也保持行优先展平；原始矩阵形状从 info.dim 读取。逻辑 Bool 标签不会改变 Parquet 数值列的浮点存储。

## 把数据交给 Plot

Plot 通过 Python 使用 Loader 或内存 Recorder：按完整列名选择变量和 batch 后调用 `panel.record_line(...)`，无需在浏览器扫描目录，也无需重新加载模型。一般数组计算结果可直接使用 `panel.line(x=..., y=...)`。

Plot 的安装与用法见 [Plot](/guide/components/plot)；模型拓扑查看见 [Graph](/guide/components/graph)；记录目录的通用约定见[记录与回读](/guide/runtime/recording)。需要直接分析或集成文件时，参阅开发者手册的[记录器与 Parquet 布局](/dev/components/std/08-runtime-record)，其中详细说明行列结构、batch、矩阵分量和 JSON 元数据。

## 边界与常见坑

| 现象 | 先查什么 |
| --- | --- |
| 列名对不上 | 列名可能是布局简写，回读使用匹配模型与完整路径，例如 `Root.plant::state` |
| `Loader` 取到空数据 | 检查 `filename` 是否与 `save(...)` 的名字一致，以及 `time_range` / `batch_id` 过滤是否过窄 |
| 数组类型不对 | 传入的值应来自同一模型的后端；`DM`、JAX 数组本身都可直接记录 |
| 异步记录丢尾部 | 退出前 `await save(stem)` 再 `await close()` |
| 队列满或丢样本 | 用 `await record(...)` 等待空位，或调整容量与 `drop_policy` |
| 批量数据形状不合 | 批量数组是 `(batch, steps, dim)`；`times` 可共享 `(steps,)` 时间戳，也可使用 `(batch, steps)` |
| 想直接画图却打不开数据 | 记录目录里要有 `.parquet` 与元数据文件，用 Loader 按文件名读取，再调用 record_line |

## 这一章用到的 API

- [记录与回读](/api/std/runtime/record/index)：`Recorder`、`AsyncRecorder`、`Loader`、`RecordSample`
- [记录与回读](/guide/runtime/recording)：列名解析、批量与异步的通用约定
- [Plot](/guide/components/plot)：Python 选择记录曲线；[Graph](/guide/components/graph)：查看模型拓扑
- [运行与变量视图](/guide/components/core/04-run)：`model.to_numpy(...)` 与完整路径
