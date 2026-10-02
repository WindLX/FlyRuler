# 循环与调度

对应主题：`std.loops`。对应示例：`packages/fly_ruler/examples/std/loops.py`。

仿真循环负责按固定步长推进模型，并让采集、输入、记录这些任务按确定的顺序执行。std 提供两种循环：`SyncLoop` 按仿真时间定步推进，`AsyncRealtimeLoop` 按真实时间等待，适合软实时场景。

## 最小可运行

先准备一个供循环推进的模型：

<<< @/../packages/fly_ruler/examples/std/loops.py#02-loops-1

循环里的共享状态放在 `SimulationContext` 里，模型本身被包成一个任务：

<<< @/../packages/fly_ruler/examples/std/loops.py#02-loops-2

`SyncLoop(context, tasks)` 按任务的 `stage`、`order` 与 `wait_for` 排出执行顺序——传入顺序不等于执行顺序：

<<< @/../packages/fly_ruler/examples/std/loops.py#02-loops-3

`loop.run(max_steps=5)` 返回每个任务名到 `LoopStats` 的映射；`loop.tasks` 是排序后的任务列表，`loop.ctx` 就是传进去的那个上下文对象。

## 任务字段

`LoopTask` 的字段决定「什么时候跑、能不能并行、超限怎么办」：

| 字段 | 说明 |
| --- | --- |
| `name` | 任务名，`wait_for` 与统计结果都用它引用 |
| `fn` | 回调，同步循环用普通函数，异步循环用 `async def` |
| `rate_hz` | 任务自身的执行频率，低于循环频率时按步跳过 |
| `stage` / `order` | 排序依据：先按 `stage`，同 stage 内按 `order` |
| `wait_for` | 必须等待的同一步任务名（只能等更早的任务，否则声明即报错） |
| `mode` | `TaskMode.BLOCKING`、`BACKGROUND`、`DETACHED` |
| `overrun` | `OverrunPolicy.ALLOW_OVERLAP`、`BLOCK`、`CANCEL_PREVIOUS`、`QUEUE_LATEST`、`SKIP` |
| `enabled` | 临时停用任务而不改列表 |

`make_discrete_model_task(model, ...)` 是给模型准备的任务工厂：它从 `ctx.state` 里读 `x_key`、`xd_key`、`u_key`、`p_key` 指定的数组，调用 `discrete_fn` 推进，并把结果写回 `y_key` 与 `effects_key`；默认键名就是 `x`/`xd`/`u`/`p`/`y`/`effects`。

## 上下文与统计

`SimulationContext` 里有两类槽位：`ctx.state` 放数组（`x`、`xd`、`u`、`p`、`y`、`effects`），`ctx.data` 放任意业务数据。`ctx.dt`、`ctx.step`、`ctx.time`、`ctx.wall_time`、`ctx.running`、`ctx.stop_reason` 由循环维护；调 `ctx.request_stop("原因")` 可以请求退出。

`LoopStats` 记录每个任务的执行情况：

| 字段 | 含义 |
| --- | --- |
| `runs`、`skipped`、`cancelled` | 实际执行次数、按频率跳过的次数、被策略取消的次数 |
| `queued_latest`、`overlaps` | 排队最新值与重叠执行的次数 |
| `missed_deadlines` | 软实时循环里错过的截止时间数 |
| `last_runtime_s`、`max_runtime_s` | 单次执行耗时与最大耗时 |
| `max_lag_s` | 最大滞后 |
| `last_started_time`、`last_finished_time` | 最近一次开始与结束的仿真时间 |

## 异步软实时

把 `SyncLoop` 换成 `AsyncRealtimeLoop`，回调写成 `async def`，循环就会按真实时间等待：

<<< @/../packages/fly_ruler/examples/std/loops.py#02-loops-4

`asyncio.run(async_loop.run(max_steps=3))` 的返回值结构与同步循环相同。不想自己建循环对象时，用 `run_sync(context, tasks, max_steps=...)` 与 `run_async_realtime(context, tasks, max_steps=...)` 这两个快捷入口。

## 边界与常见坑

| 现象 | 先查什么 |
| --- | --- |
| 执行顺序和传入顺序不一致 | 任务按 `stage` / `order` 排序，`loop.tasks` 才是真实顺序 |
| 声明 `wait_for` 直接报错 | 只能等待同一 stage 内更早的任务；跨 stage 的依赖要用 stage 顺序表达 |
| 模型不前进 | 上下文里缺 `x`/`u`/`p` 等键，或任务没启用 `make_discrete_model_task` |
| 实时循环追不上 | 看 `missed_deadlines` 与 `max_lag_s`，再决定放宽 `rate_hz` 或调整 `overrun` 策略 |
| 任务被跳过 | `rate_hz` 低于循环频率时按步跳过是正常行为，看 `skipped` |
| 循环退出原因不明 | 读 `ctx.stop_reason`；`request_stop` 传的原因会保留下来 |
| 两种循环混用 | 同步循环的回调应是普通函数，异步回调放在 `AsyncRealtimeLoop` 里 |

## 这一章用到的 API

- [运行期循环](/api/std/runtime/loop/index)：`SyncLoop`、`AsyncRealtimeLoop`、`LoopTask`、`TaskMode`、`OverrunPolicy`
- [运行期循环](/api/std/runtime/loop/index)：`SimulationContext`、`LoopStats`、`make_discrete_model_task`、`run_sync`、`run_async_realtime`
- [运行与变量视图](/guide/components/core/04-run)：`discrete_fn` 的入参与返回
- [记录与回读](/guide/components/std/03-record)：把循环结果写进 Parquet
