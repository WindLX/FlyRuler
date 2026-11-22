# 编排仿真循环

`fly_ruler_std.runtime.loop` 用于按确定顺序调度输入生成、模型步进、控制器计算与数据记录任务，并统计每个任务的执行耗时。其中 `SyncLoop` 按仿真时间定步推进，`AsyncRealtimeLoop` 按真实墙钟时间等待，适合软实时联调。

对应示例：`packages/fly_ruler/examples/std/loops.py`。

## 最小可运行示例

首先准备编译好的模型：

<<< @/../packages/fly_ruler/examples/std/loops.py#02-loops-1

接着创建共享的 `SimulationContext`（存放状态向量与业务数据），并用 `make_discrete_model_task` 将模型封装为调度任务：

<<< @/../packages/fly_ruler/examples/std/loops.py#02-loops-2

最后将任务列表交给 `SyncLoop` 运行：

<<< @/../packages/fly_ruler/examples/std/loops.py#02-loops-3

`loop.run(max_steps=5)` 会返回每个任务名到 `LoopStats` 的映射；实际执行顺序由任务的 `stage`、`order` 与 `wait_for` 决定，可通过 `loop.tasks` 查看排序结果。

## 任务配置与共享上下文

`LoopTask` 控制每个任务的执行时机与并发策略：

| 字段 | 说明 |
| --- | --- |
| `name` | 任务标识，供 `wait_for` 引用及统计结果索引 |
| `fn` | 回调函数（同步循环用普通函数，异步循环用 `async def`） |
| `rate_hz` | 任务执行频率；低于循环主频时自动按步跳过 |
| `stage` / `order` | 调度优先级：先按 `stage` 升序，同 `stage` 内按 `order` 升序 |
| `wait_for` | 同 `stage` 内必须等待的前置任务名 |
| `mode` | `TaskMode.BLOCKING`、`BACKGROUND`、`DETACHED` |
| `overrun` | 超限策略：`ALLOW_OVERLAP`、`BLOCK`、`CANCEL_PREVIOUS`、`QUEUE_LATEST`、`SKIP` |
| `enabled` | 布尔开关，用于临时停用任务 |

`SimulationContext` 分为两类槽位：`ctx.state` 存放数组（默认键名 `x`、`xd`、`u`、`p`、`y`、`effects`，与 `make_discrete_model_task` 自动对接），`ctx.data` 存放任意自定义业务对象。循环会自动维护 `ctx.dt`、`ctx.step`、`ctx.time`、`ctx.wall_time` 与 `ctx.running`，任务内部可通过 `ctx.request_stop("原因")` 优雅终止循环。

::: details `LoopStats` 统计字段说明

- `runs`、`skipped`、`cancelled`：实际执行次数、按降频跳过的次数、被超限策略取消的次数
- `queued_latest`、`overlaps`、`missed_deadlines`：排队次数、重叠执行次数、错过的实时截止时间数
- `last_runtime_s`、`max_runtime_s`、`max_lag_s`：单步耗时、最大耗时与最大滞后
- `last_started_time`、`last_finished_time`：最近一次执行对应的仿真时间

:::

## 异步软实时循环

将 `SyncLoop` 替换为 `AsyncRealtimeLoop` 并把回调写成 `async def`，即可按真实时间节拍运行：

<<< @/../packages/fly_ruler/examples/std/loops.py#02-loops-4

如果不需要手动持有循环实例，可以直接使用快捷函数 `run_sync(context, tasks, max_steps=...)` 或 `run_async_realtime(context, tasks, max_steps=...)`。

## 常见报错排查

| 现象 | 排查方向 |
| --- | --- |
| 任务执行顺序与列表顺序不同 | 循环按 `stage` 与 `order` 排序，查看 `loop.tasks` 确认实际顺序 |
| 声明 `wait_for` 时报错 | `wait_for` 仅支持等待同一 `stage` 内更早的任务；跨阶段依赖请调整 `stage` |
| 模型状态没有前进 | 检查 `ctx.state` 是否已初始化 `x`/`u`/`p`，以及任务列表是否包含 `make_discrete_model_task` |
| 实时循环频繁超限 | 查看 `LoopStats` 的 `missed_deadlines` 与 `max_lag_s`，适当降低 `rate_hz` 或调整 `overrun` 策略 |
| 循环提前退出 | 检查 `ctx.stop_reason`，确认是否有任务调用了 `ctx.request_stop(...)` |

## 下一步

- [运行期循环 API](/api/std/runtime/loop/)：`SyncLoop`、`AsyncRealtimeLoop`、`LoopTask` 与 `SimulationContext` 完整签名
- [运行与变量视图](/guide/runtime/run)：了解 `discrete_fn` 的参数与返回结构
- [记录与回读](/examples/record-trajectories)：在循环中接入同步或异步 Parquet 记录器
