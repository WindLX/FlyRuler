# 循环、任务与记录调度

`runtime/loop/` 把执行函数组织成任务，维护时间、阶段顺序和超限统计；它不负责数据文件写入。

## 模块与不变量

| 模块 | 内容 |
| --- | --- |
| `loop/task.py` | `LoopTask`（任务描述，`__post_init__` 做校验）、`TaskMode`、`OverrunPolicy`、`LoopStats` |
| `loop/context.py` | `SimulationContext`：任务间共享状态，`request_stop(reason)` 请求收尾，`advance()` 推进内部计数 |
| `loop/runner.py` | `SyncLoop`（确定性定步长）、`AsyncRealtimeLoop`（软实时）、`run_sync(...)` 入口；内部有 `_TaskRuntime.due`、`_sort_tasks`、`_interval_steps`、`_validate_tasks` |
| `loop/helpers.py` | `make_discrete_model_task(...)`：为离散编译模型造一个标准任务 |

设计要点：

- **排序先于执行**：`_sort_tasks` 按阶段、同阶段 order 与名称排序；`_validate_tasks` 检查重名和未知依赖。`wait_for` 不负责拓扑重排，也不做独立的环检测；同步循环在运行时检查同一步到期的依赖是否已经完成。
- **确定性**：`SyncLoop` 按固定步长推进，同一输入与同一后端重复运行结果一致；`AsyncRealtimeLoop` 只保证软实时。
- **超限可见**：每个任务一份 `LoopStats`；`_record_runtime` 更新完成次数和运行耗时，异步调度另行更新滞后、跳过、取消与重叠统计。`OverrunPolicy` 处理尚未完成的前一次任务，不等同于仿真停止策略。
- **停止是协作的**：任务里调 `ctx.request_stop("原因")`，循环在步边界收尾并保留 `ctx.stop_reason`。

`make_discrete_model_task` 是最常用的起步方式：给定模型、任务名称与执行频率，它产生一个符合调度协议的任务，把 `discrete_fn` 的结果写回上下文。

## 时间、频率与排序

`SimulationContext` 持有 `dt`、`time`、`step`、`wall_time`、`state`、`data` 与停止标记。`state` 和 `data` 是任务共享的可变字典：前者存模型向量，后者存临时消息；循环不根据键名检查模型维度。`advance()` 在一轮任务后将 step 加一、time 加 dt，wall_time 则取单调墙上时钟。

`_interval_steps` 用 `max(1, round(1 / (rate_hz * ctx.dt)))` 将频率量化为整数步间隔。例如 `dt=0.01` 时 50 Hz 每两步执行，30 Hz 量化为每三步、实际约 33.3 Hz。高于基频的任务也只能每步执行一次。此调度不是连续时间事件队列，不能把任意输入频率都当成精确实现。

默认阶段顺序为 input → control → dynamics → sensor → io → record；未知阶段排在已知阶段之后，再按阶段名称、order 和任务名称排序。`wait_for` 的名字必须存在，但它不会改变这个顺序。同步循环只检查“本步到期”的依赖：慢频依赖不在本步到期时，其他任务可能读取其上次写入的值。

`make_discrete_model_task` 每次调用 `model.discrete_fn(ctx.time, ...)`，模型推进的是编译时的 `model.dt`，循环推进的是 `ctx.dt`。若降低模型任务频率却不调整模型步长，两套时间就会错位；同频基本用法应让模型任务每轮到期且两种 dt 一致。

## 同步与软实时的执行差异

`SyncLoop.run` 在每步执行前检查停止条件，依次调用到期任务，记录耗时，再推进上下文。同步任务返回 awaitable 或使用异步函数会报 `TypeError`。它不会按墙上时钟 sleep，也不使用异步后台任务的重叠策略。

`AsyncRealtimeLoop.run` 使用单调时钟规划 next_tick，按模式安排到期任务，再 advance 并 sleep 到下一拍。已经落后时重新定位节拍，不能保证硬实时截止时间。任务的 mode 决定是否等待；后台任务通过 asyncio 调度，普通同步回调仍在事件循环中执行，不自动放入线程池。

| 模式或策略            | 后台任务仍在运行时的行为                     |
| --------------------- | -------------------------------------------- |
| `TaskMode.BLOCKING`   | 调度后等待本次执行完成                       |
| `TaskMode.BACKGROUND` | 允许回调跨越调度步，后续执行受 overrun 控制  |
| `OverrunPolicy.BLOCK` | 等待前一次完成后再启动                       |
| `SKIP`                | 放弃本次调度，增加 skipped                   |
| `CANCEL_PREVIOUS`     | 请求取消前一次，再启动新任务                 |
| `QUEUE_LATEST`        | 合并为一次最新待执行请求，不保存每个中间请求 |
| `ALLOW_OVERLAP`       | 启动并发实例，增加 overlaps                  |

异步依赖等待只处理本步到期且未标记完成的任务。所有回调都持有同一个 `ctx`，`QUEUE_LATEST` 也不会冻结入队时刻的 state/time；并发实例读写共享字典时，需要调用方保证数据所有权。模型推进和对应记录通常使用 blocking 模式，避免在尚未完成时读到不完整状态。

循环退出时会取消尚未结束的后台任务。模型任务完成、异步记录样本入队、Parquet 保存是三个不同的完成点；文件保存仍由调用方安排，不能把循环退出当成写盘完成。

## 将记录挂到推进之后

下面是集成主体，假定 `model` 已编译；完整可运行教学入口是 `examples/std/loops.py` 与 `examples/std/record.py`。

```python
from fly_ruler_std.runtime.loop import (
    LoopTask,
    SimulationContext,
    SyncLoop,
    make_discrete_model_task,
)
from fly_ruler_std.runtime.record import Loader, Recorder

ctx = SimulationContext(dt=model.dt)
ctx.state["x"] = model.x.build()  # 声明初值；未声明的分量为零
ctx.state["xd"] = model.xd.build()
ctx.state["u"] = model.u.build()  # 输入零向量；按完整路径覆盖所需控制值
ctx.state["p"] = model.p.default()

recorder = Recorder(model, output_dir="results/hover")


def record_step(ctx: SimulationContext) -> None:
    recorder.record(
        ctx.step + 1,
        ctx.time + model.dt,
        x=ctx.state["x"],
        xd=ctx.state["xd"],
        y=ctx.state["y"],
        u=ctx.state["u"],
        p=ctx.state["p"],
        effect=ctx.state["effects"],
    )


model_task = make_discrete_model_task(model, name="integrate", rate_hz=1.0 / model.dt)
record_task = LoopTask(
    name="record",
    fn=record_step,
    rate_hz=1.0 / model.dt,
    stage="record",
    wait_for=("integrate",),
)
loop = SyncLoop(ctx, [model_task, record_task])
loop.run(max_steps=2000)
recorder._save("hover")

# 回读
loader = Loader("results/hover", filename="hover", model=model)
df = loader.get_dataframe()
u = loader.get_u()
```

`SyncLoop` 不内置记录参数：记录是挂在 `record` 阶段的一个 `LoopTask`，回调里自己调 `recorder.record(...)`。`make_discrete_model_task` 把 `x`、`xd`、`u`、`p` 从 `ctx.state` 取出、推进一次并写回 `x`、`xd`、`y`、`effects`，所以记录任务要 `wait_for=("integrate",)`。

记录回调发生在推进之后，因此示例以下一步的 step/time 标记状态；`y` 与 `effects` 的计算时刻仍以 `discrete_fn` 的返回契约为准。若需要特定时刻重新观测输出，应显式调用相应执行函数，记录器不会替你重新求值。

## 修改入口与验证

任务依赖、阶段顺序与频率校验一起决定调度结果。修改调度时覆盖未知依赖、排序错误、停止请求、不同频率和超限策略；不要在任务内部再维护一套仿真时间。记录的 `step` 与 `time` 由回调显式给出，必须与步前或步后的状态语义一致。

在 `packages/fly_ruler/` 执行 `just test-python-one tests/std/runtime`；教学入口是 `examples/std/loops.py`。

## 相关页面

- [运行时导览](03-runtime.md)
- [循环与调度（用户手册）](/guide/components/std/02-loops)
- [记录器与 Parquet 布局](08-runtime-record.md)
- [循环 API](/api/std/runtime/loop/index)
