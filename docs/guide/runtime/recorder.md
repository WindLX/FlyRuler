# Recorder

将仿真数据记录为 Parquet 文件，供 `fly_ruler_plot` 可视化。

## 基本用法

```python
from fly_ruler_std.runtime.record import Recorder

recorder = Recorder(model, output_dir="./results")

# 逐步记录
for step in range(steps):
    t = step * dt
    x, xd, y, mon = discrete_fn(t, x, xd, u, p)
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
    x=None, xd=None, y=None, u=None, p=None, monitor=None,
    batch_idx=0,
)
```

输入可以是后端 Symbol（自动转为 numpy）或 numpy 数组。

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

- `simulation_data.parquet` — 主数据文件，列名为 `batch`、`step`、`time`、`x:plant.x[0]`、`y:output` 等
- `simulation_data_metadata.json` — 模型元信息（CompiledModel 序列化）

列命名约定参见 [Modeling Conventions](/guide/conventions)。

## 相关页面

- [Plot 工具](/guide/plot)
- [Modeling Conventions](/guide/conventions)
- [端到端工作流](/guide/workflow)
