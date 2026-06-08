# Recorder

将仿真数据记录为 Parquet 文件，供 `fly_ruler_plot` 可视化。

## 基本用法

```python
from fly_ruler_std.runtime import Recorder

recorder = Recorder(model, output_dir="./results")

# 逐步记录
for step in range(steps):
    t = step * dt
    x, xd, y, effects = model.continuous_fn(t, x, xd, u, p)
    recorder.record(
        step=step, time=t,
        x=x, y=y, u=u,
        batch_idx=0,
    )

recorder.save()  # 输出 simulation_data.parquet + metadata JSON
```

## `record()` 签名

```python
recorder.record(
    step: int,
    time: float,
    x=None, xd=None, y=None, u=None, p=None, effects=None,
    batch_idx=0,
)
```

输入可以是后端 Symbol（自动转为 numpy）或 numpy 数组。

也可以直接传入顶层变量名映射，Recorder 会通过 `model.x/u/y/p` 构造扁平向量：

```python
recorder.record(
    step=0,
    time=0.0,
    x={"x": [1.0, 0.0]},
    u={"control_input": 0.5},
    y={"position": 1.0},
    p={"A": A, "B": B, "C": C, "D": D},
)
```

推荐应用代码使用顶层变量名；完整 path 和扁平向量仍然兼容。

## `record_batch()` 批量记录

```python
# x/y/u 形状: (batch, steps, dim)
recorder.record_batch(
    times=times,       # (steps,) 或 (batch, steps)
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
- [Modeling Conventions](/guide/conventions)
- [端到端工作流](/guide/workflow)
