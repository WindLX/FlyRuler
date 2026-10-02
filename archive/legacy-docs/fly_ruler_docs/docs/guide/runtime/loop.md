# Simulation Loop

`fly_ruler_std.runtime.loop` 提供轻量仿真循环工具。它不替用户封装飞行器、控制器、传感器或外部通信协议，只负责常见的固定步长调度：任务频率、阶段顺序、依赖等待和慢任务处理。

## 核心类型

```python
from fly_ruler_std.runtime import (
    SimulationContext,
    LoopTask,
    OverrunPolicy,
    run_sync,
    run_async_realtime,
    make_discrete_model_task,
    TaskMode,
)
```

| 类型 / 函数 | 说明 |
| --- | --- |
| `SimulationContext` | 共享上下文，包含 `time`、`step`、`dt`、`state`、`data` 和停止标志 |
| `LoopTask` | 用户任务声明：名称、函数、频率、阶段、依赖、阻塞模式和 overrun 策略 |
| `SyncLoop` / `run_sync()` | 确定性固定步长循环，不等待真实时间，适合测试和离线仿真 |
| `AsyncRealtimeLoop` / `run_async_realtime()` | 基于 `asyncio` 的 soft realtime 循环，适合 I/O 和实时联调 |
| `make_discrete_model_task()` | 把 `model.discrete_fn()` 包装为一个普通 dynamics task |

## SimulationContext

```python
ctx = SimulationContext(dt=1.0 / 400.0)
ctx.state.update(
    {
        "x": x0,
        "xd": xd0,
        "u": u0,
        "p": p,
    }
)
ctx.data["last_px4_controls"] = None
```

`state` 用于放模型状态、控制量、传感器状态等长期数据；`data` 用于放临时消息、诊断信息或外部 I/O 缓存。任务可以调用 `ctx.request_stop("reason")` 请求循环退出。

## LoopTask

```python
task = LoopTask(
    name="aircraft",
    fn=aircraft_step,
    rate_hz=400,
    stage="dynamics",
    order=0,
    wait_for=["controller"],
    mode=TaskMode.BLOCKING,
    overrun=OverrunPolicy.BLOCK,
)
```

| 参数 | 说明 |
| --- | --- |
| `rate_hz` | task 独立触发频率。循环按 `ctx.dt` 折算为整数步间隔 |
| `stage` | 粗粒度阶段，默认顺序为 `input -> control -> dynamics -> sensor -> io -> record` |
| `order` | 同一 stage 内的稳定排序 |
| `wait_for` | 当前 tick 内必须等待完成的 task 名称 |
| `mode` | `TaskMode.BLOCKING`、`BACKGROUND` 或 `DETACHED` |
| `overrun` | `OverrunPolicy.BLOCK`、`SKIP`、`CANCEL_PREVIOUS`、`QUEUE_LATEST`、`ALLOW_OVERLAP` |

`sync` 模式只接受同步函数；如果 task 是 `async def` 或返回 awaitable，会抛出清晰错误。 `async_realtime` 模式支持同步函数和 async 函数混合。

## 离线同步仿真

```python
from fly_ruler_std.runtime import SimulationContext, LoopTask, run_sync

ctx = SimulationContext(dt=0.01)
ctx.state.update({"x": x0, "xd": xd0, "u": u0, "p": p})


def aircraft_step(ctx):
    x, xd, y, effects = model.discrete_fn(
        ctx.time,
        ctx.state["x"],
        ctx.state["xd"],
        ctx.state["u"],
        ctx.state["p"],
    )
    ctx.state.update({"x": x, "xd": xd, "y": y, "effects": effects})


stats = run_sync(
    ctx,
    [LoopTask("aircraft", aircraft_step, rate_hz=100, stage="dynamics")],
    duration=5.0,
)
```

`run_sync()` 不等待 wall clock，适合回归测试、批量仿真和快速 sweep。

## 异步实时仿真

```python
from fly_ruler_std.runtime import LoopTask, SimulationContext, run_async_realtime

ctx = SimulationContext(dt=1.0 / 400.0)

tasks = [
    LoopTask("input", recv_input, rate_hz=100, stage="input"),
    LoopTask(
        "controller", controller, rate_hz=100, stage="control", wait_for=["input"]
    ),
    LoopTask("aircraft", aircraft_step, rate_hz=400, stage="dynamics"),
    LoopTask("sensor", sensor_step, rate_hz=250, stage="sensor", wait_for=["aircraft"]),
    LoopTask(
        "send",
        send_external,
        rate_hz=100,
        stage="io",
        mode=TaskMode.BACKGROUND,
        overrun=OverrunPolicy.SKIP,
    ),
    LoopTask(
        "record",
        record_step,
        rate_hz=50,
        stage="record",
        mode=TaskMode.BACKGROUND,
        overrun=OverrunPolicy.QUEUE_LATEST,
    ),
]

stats = await run_async_realtime(ctx, tasks)
```

`AsyncRealtimeLoop` 是 soft realtime 调度器，不承诺硬实时。系统持续 overrun 时，它会按 task 的 `overrun` 策略跳过、等待、取消或排队最新请求，并在 `LoopStats` 中记录运行次数、跳过次数、取消次数、最大 runtime 和最大 lag。

## 包装 CompiledModel

```python
from fly_ruler_std.runtime import make_discrete_model_task

aircraft = make_discrete_model_task(
    model,
    name="aircraft",
    rate_hz=400,
    x_key="x",
    xd_key="xd",
    u_key="u",
    p_key="p",
)
```

该 helper 只调用 `model.discrete_fn(ctx.time, x, xd, u, p)`，并把 `x/xd/y/effects` 写回 `ctx.state`。复杂控制映射、传感器、PX4/proto/fly_stick I/O 应作为独立 `LoopTask` 由用户显式组织。

## 相关页面

- [Recorder](/guide/runtime/recorder)
- [PX4 SDK](/guide/px4)
- [Plot 工具](/guide/plot)
