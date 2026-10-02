# Recorder

将单个 CompiledModel 的仿真数据记录为 Parquet 文件，供 `fly_ruler_plot` 离线可视化和数值回归。实时遥测由 `fly_ruler_proto_python` 独立承担，不与 Recorder 耦合。

## 基本用法

```python
from fly_ruler_std.runtime import Recorder

recorder = Recorder(model, output_dir="./results")

# 逐步记录
for step in range(steps):
    t = step * dt
    x, xd, y, effects = model.discrete_fn(t, x, xd, u, p)
    recorder.record(
        step=step,
        time=t,
        x=x,
        y=y,
        u=u,
        batch_idx=0,
    )

recorder.save()  # 输出 simulation_data.parquet + metadata JSON
```

## `record()` 签名

```python
recorder.record(
    step: int,
    time: float,
    x=None, xd=None, y=None, u=None, p=None, effect=None,
    batch_idx=0,
)
```

公开边界接受 `np.ndarray`、标量/序列或映射；Recorder 会在记录边界归一化并复制为 flat NumPy array，不保留后端 Symbol 或调用方可变数组引用。

也可以直接传入变量映射，Recorder 会通过 `model.x/xd/u/p/y/effects` 的布局构造扁平向量。模型代码推荐使用完整 path：

```python
recorder.record(
    step=0,
    time=0.0,
    x={"Root.plant::x": [1.0, 0.0]},
    u={"Root::control_input": 0.5},
    y={"Root::position": 1.0},
    p={"Root.plant::A": A, "Root.plant::B": B, "Root.plant::C": C, "Root.plant::D": D},
)
```

唯一短名称也可解析，但不要依赖同名变量的猜测。

## AsyncRecorder

实时仿真中不要在主 tick 中做 Parquet 写入或大量向量转换。`AsyncRecorder` 使用 `asyncio.Queue` 和后台 worker 处理记录，主循环可以调用 `record_nowait()`：

```python
from fly_ruler_std.runtime import AsyncRecorder

async with AsyncRecorder(
    model,
    output_dir="./results",
) as recorder:
    recorder.record_nowait(step=i, time=t, x=x, xd=xd, u=u, y=y)

    # 仿真结束或检查点时落盘
    await recorder.save("simulation_data")
```

`drop_policy` 可选：

| 策略          | 行为                               |
| ------------- | ---------------------------------- |
| `raise`       | 队列满时抛出 `asyncio.QueueFull`   |
| `drop_newest` | 队列满时丢弃当前记录               |
| `drop_oldest` | 队列满时丢弃最旧记录，保留最新状态 |

## 与实时遥测配合

一个 loop 可以为多个 CompiledModel 分别创建 Recorder，同时由普通 I/O task 使用 `FlyRulerClient.publish_telemetry()` 发布多个不同频率的 schema-first stream。Recorder 的 Parquet 是本地权威数据；Proto 使用 UDP best-effort 传输并保存所有实际收到的样本，适合实时监控和回放。

## `record_batch()` 批量记录

```python
# x/y/u 形状: (batch, steps, dim)
recorder.record_batch(
    times=times,  # (steps,) 或 (batch, steps)
    x=x_batch,
    y=y_batch,
    u=u_batch,
)
recorder.save()
```

适合仿真完成后一次写入全部数据。

## 输出格式

`Recorder.save()` 在 `output_dir` 中生成：

- `simulation_data.parquet` — 主数据文件，列名为 `batch`、`step`、`time`、`x:x[0]`、`y:position` 等
- `simulation_data_metadata.json` — 模型元信息（CompiledModel 序列化）

列名优先使用 `model.x/u/y/p` 中的语义名。若一个 alias 映射到多个底层变量，列名会自动加上底层限定名以保持唯一。

列命名约定参见 [Modeling Conventions](/guide/conventions)。

## Loader — 回读 Recorded 数据

`Loader` 用于读取 Recorder 保存的 Parquet + 元数据，支持按路径和变量名结构化访问：

```python
from fly_ruler_std.runtime import Loader

loader = Loader("./results", model=None)
# 若提供 CompiledModel，支持按顶层变量名访问：
# loader = Loader("./results", model=model)

# 按路径读取信号
x_data = loader.get_x("Root.ss::x", index=0)
y_data = loader.get_y(timerange=(0.0, 1.0))

# 按 batch 获取 DataFrame
df = loader.get_dataframe(batch_idx=0)

# 查询元数据
print(f"Total records: {loader.total_records}")
print(f"Batches: {loader.batches}")
print(f"Time range: {loader.time_range}")
```

`Loader` 属性：`columns`、`total_records`、`batches`、`time_range`、`compiled_model_info`、`dataframe`、`model`（可选）。

## 相关页面

- [Plot 工具](/guide/plot)
- [Simulation Loop](/guide/runtime/loop)
- [Modeling Conventions](/guide/conventions)
- [端到端工作流](/guide/workflow)
