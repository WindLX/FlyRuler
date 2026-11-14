# fly_ruler_std.runtime.loop

> 本页由 `fr-docs-dev gen-api` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

仿真循环子包：任务、上下文与同步/异步执行器。

## 公开成员

| 名称                                                    | 类型 | 定义位置 |
| ------------------------------------------------------- | ---- | -------- |
| [`SimulationContext`](#simulationcontext)               | 类   | 本页     |
| [`LoopTask`](#looptask)                                 | 类   | 本页     |
| [`SyncLoop`](#syncloop)                                 | 类   | 本页     |
| [`AsyncRealtimeLoop`](#asyncrealtimeloop)               | 类   | 本页     |
| [`TaskMode`](#taskmode)                                 | 类   | 本页     |
| [`OverrunPolicy`](#overrunpolicy)                       | 类   | 本页     |
| [`LoopStats`](#loopstats)                               | 类   | 本页     |
| [`make_discrete_model_task`](#make_discrete_model_task) | 函数 | 本页     |
| [`run_async_realtime`](#run_async_realtime)             | 函数 | 本页     |
| [`run_sync`](#run_sync)                                 | 函数 | 本页     |

## 定义

<a id="simulationcontext"></a>

### `SimulationContext`

```python
class SimulationContext(dt: float, time: float = 0.0, step: int = 0, wall_time: float = time_module.monotonic(), state: dict[str, object] = dict(), data: dict[str, object] = dict(), running: bool = True, stop_reason: str | None = None)
```

仿真循环任务间共享的可变上下文。

<a id="simulationcontext-dt"></a>

#### `dt`

```python
dt: float
```

固定仿真步长，单位秒，必须为正。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/loop/context.py:16`

<a id="simulationcontext-time"></a>

#### `time`

```python
time: float = 0.0
```

当前仿真时间，单位秒。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/loop/context.py:19`

<a id="simulationcontext-step"></a>

#### `step`

```python
step: int = 0
```

已完成的仿真步数。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/loop/context.py:22`

<a id="simulationcontext-wall_time"></a>

#### `wall_time`

```python
wall_time: float = field(default_factory=time_module.monotonic)
```

最近一次推进时的墙上时钟时间，单位秒，取自 `time.monotonic`。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/loop/context.py:25`

<a id="simulationcontext-state"></a>

#### `state`

```python
state: dict[str, object] = field(default_factory=dict)
```

任务间共享的模型状态，按用户约定的键存取。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/loop/context.py:28`

<a id="simulationcontext-data"></a>

#### `data`

```python
data: dict[str, object] = field(default_factory=dict)
```

任务间共享的临时消息与诊断数据。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/loop/context.py:31`

<a id="simulationcontext-running"></a>

#### `running`

```python
running: bool = True
```

循环是否继续运行；`request_stop` 会将其置为 `False`。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/loop/context.py:34`

<a id="simulationcontext-stop_reason"></a>

#### `stop_reason`

```python
stop_reason: str | None = None
```

请求停止时记录的原因；未请求停止为 `None`。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/loop/context.py:37`

<a id="simulationcontext-request_stop"></a>

#### `request_stop`

```python
def request_stop(reason: str | None = None) -> None
```

请求停止循环。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>reason</code> | <code>str \| None</code> | <code>None</code> | 停止原因，写入 <code>stop_reason</code>；<code>None</code> 表示不记录原因。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/loop/context.py:46`

<a id="simulationcontext-advance"></a>

#### `advance`

```python
def advance() -> None
```

推进一个步长：步数加一、仿真时间增加 `dt` 并刷新 `wall_time`。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/loop/context.py:55`

<a id="simulationcontext-__init__"></a>

#### `__init__`

```python
def __init__(dt: float, time: float = 0.0, step: int = 0, wall_time: float = time_module.monotonic(), state: dict[str, object] = dict(), data: dict[str, object] = dict(), running: bool = True, stop_reason: str | None = None) -> None
```

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/loop/context.py`

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/loop/context.py:12`

<a id="looptask"></a>

### `LoopTask`

```python
class LoopTask(name: str, fn: Callable[[SimulationContext], object], rate_hz: float, stage: str = 'dynamics', order: int = 0, wait_for: Sequence[str] = tuple(), mode: TaskMode = TaskMode.BLOCKING, overrun: OverrunPolicy = OverrunPolicy.BLOCK, enabled: bool = True)
```

由运行时循环调度的用户任务。

<a id="looptask-name"></a>

#### `name`

```python
name: str
```

任务唯一名称，同一循环内不可重复。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/loop/task.py:111`

<a id="looptask-fn"></a>

#### `fn`

```python
fn: Callable[[SimulationContext], object]
```

任务回调，接收 `SimulationContext`，可为同步或异步函数。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/loop/task.py:114`

<a id="looptask-rate_hz"></a>

#### `rate_hz`

```python
rate_hz: float
```

任务执行速率，单位赫兹，必须为正。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/loop/task.py:117`

<a id="looptask-stage"></a>

#### `stage`

```python
stage: str = 'dynamics'
```

任务所属阶段，用于阶段顺序排序，默认 `dynamics`。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/loop/task.py:120`

<a id="looptask-order"></a>

#### `order`

```python
order: int = 0
```

同阶段内的排序键，默认 0。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/loop/task.py:123`

<a id="looptask-wait_for"></a>

#### `wait_for`

```python
wait_for: Sequence[str] = field(default_factory=tuple)
```

需要先完成的任务名序列，默认空。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/loop/task.py:126`

<a id="looptask-mode"></a>

#### `mode`

```python
mode: TaskMode = TaskMode.BLOCKING
```

执行模式，默认 `TaskMode.BLOCKING`。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/loop/task.py:129`

<a id="looptask-overrun"></a>

#### `overrun`

```python
overrun: OverrunPolicy = OverrunPolicy.BLOCK
```

任务溢出策略，默认 `OverrunPolicy.BLOCK`。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/loop/task.py:132`

<a id="looptask-enabled"></a>

#### `enabled`

```python
enabled: bool = True
```

是否参与调度，默认 `True`。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/loop/task.py:135`

<a id="looptask-__init__"></a>

#### `__init__`

```python
def __init__(name: str, fn: Callable[[SimulationContext], object], rate_hz: float, stage: str = 'dynamics', order: int = 0, wait_for: Sequence[str] = tuple(), mode: TaskMode = TaskMode.BLOCKING, overrun: OverrunPolicy = OverrunPolicy.BLOCK, enabled: bool = True) -> None
```

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/loop/task.py`

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/loop/task.py:107`

<a id="syncloop"></a>

### `SyncLoop`

```python
class SyncLoop(ctx: SimulationContext, tasks: Sequence[LoopTask], *, stage_order: Sequence[str] | None = None)
```

确定性定步长仿真循环。

<a id="syncloop-__init__"></a>

#### `__init__`

```python
def __init__(ctx: SimulationContext, tasks: Sequence[LoopTask], *, stage_order: Sequence[str] | None = None) -> None
```

按阶段与顺序整理任务、校验依赖并建立统计表。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>ctx</code> | <code>SimulationContext</code> | <code>—</code> | 循环共享的仿真上下文。 |
| <code>tasks</code> | <code>Sequence[LoopTask]</code> | <code>—</code> | 待调度的任务序列。 |
| <code>stage_order</code> | <code>Sequence[str] \| None</code> | <code>None</code> | 阶段顺序；<code>None</code> 使用 <code>DEFAULT_STAGE_ORDER</code>。 |

**异常**

| 类型 | 说明 |
| --- | --- |
| <code>ValueError</code> | 任务名重复，或 <code>wait_for</code> 引用了未知任务。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/loop/runner.py:82`

<a id="syncloop-ctx"></a>

#### `ctx`

```python
ctx = ctx
```

循环共享的仿真上下文。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/loop/runner.py:101`

<a id="syncloop-tasks"></a>

#### `tasks`

```python
tasks = ordered
```

按阶段、顺序与名称排序后的任务列表。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/loop/runner.py:103`

<a id="syncloop-stats"></a>

#### `stats`

```python
stats = {task.name: LoopStats() for task in ordered}
```

任务名到运行统计 `LoopStats` 的映射。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/loop/runner.py:105`

<a id="syncloop-run"></a>

#### `run`

```python
def run(*, duration: float | None = None, max_steps: int | None = None, stop_when: StopWhen | None = None, timeout_wall_s: float | None = None) -> dict[str, LoopStats]
```

同步推进仿真直到满足任一停止条件。

每个步长内按 `tasks` 顺序执行到期任务，随后调用 `ctx.advance()` 前进。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>duration</code> | <code>float \| None</code> | <code>None</code> | 仿真时长上限，单位秒；<code>None</code> 表示不限。 |
| <code>max_steps</code> | <code>int \| None</code> | <code>None</code> | 仿真步数上限；<code>None</code> 表示不限。 |
| <code>stop_when</code> | <code>StopWhen \| None</code> | <code>None</code> | 接收上下文、返回是否停止的回调；<code>None</code> 表示不检查。 |
| <code>timeout_wall_s</code> | <code>float \| None</code> | <code>None</code> | 墙上时钟运行上限，单位秒；超时后以 <code>timeout_wall_s</code> 为原因请求停止；<code>None</code> 表示不限。 |

**返回**

| 类型                              | 说明                                     |
| --------------------------------- | ---------------------------------------- |
| <code>dict[str, LoopStats]</code> | 任务名到 <code>LoopStats</code> 的映射。 |

**异常**

| 类型                      | 说明                               |
| ------------------------- | ---------------------------------- |
| <code>RuntimeError</code> | 同步依赖在同一步内尚未完成。       |
| <code>TypeError</code>    | 任务为异步函数，或返回可等待对象。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/loop/runner.py:108`

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/loop/runner.py:79`

<a id="asyncrealtimeloop"></a>

### `AsyncRealtimeLoop`

```python
class AsyncRealtimeLoop(ctx: SimulationContext, tasks: Sequence[LoopTask], *, stage_order: Sequence[str] | None = None)
```

基于 asyncio 的尽力而为软实时定步长循环。

<a id="asyncrealtimeloop-__init__"></a>

#### `__init__`

```python
def __init__(ctx: SimulationContext, tasks: Sequence[LoopTask], *, stage_order: Sequence[str] | None = None) -> None
```

按阶段与顺序整理任务并建立各任务的运行时状态。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>ctx</code> | <code>SimulationContext</code> | <code>—</code> | 循环共享的仿真上下文。 |
| <code>tasks</code> | <code>Sequence[LoopTask]</code> | <code>—</code> | 待调度的任务序列。 |
| <code>stage_order</code> | <code>Sequence[str] \| None</code> | <code>None</code> | 阶段顺序；<code>None</code> 使用 <code>DEFAULT_STAGE_ORDER</code>。 |

**异常**

| 类型 | 说明 |
| --- | --- |
| <code>ValueError</code> | 任务名重复，或 <code>wait_for</code> 引用了未知任务。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/loop/runner.py:183`

<a id="asyncrealtimeloop-ctx"></a>

#### `ctx`

```python
ctx = ctx
```

循环共享的仿真上下文。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/loop/runner.py:202`

<a id="asyncrealtimeloop-tasks"></a>

#### `tasks`

```python
tasks = ordered
```

按阶段、顺序与名称排序后的任务列表。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/loop/runner.py:204`

<a id="asyncrealtimeloop-stats"></a>

#### `stats`

```python
stats: dict[str, LoopStats]
```

任务名到运行统计 `LoopStats` 的映射。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/loop/runner.py:215`

<a id="asyncrealtimeloop-run"></a>

#### `run`

```python
def run(*, duration: float | None = None, max_steps: int | None = None, stop_when: StopWhen | None = None) -> dict[str, LoopStats]
```

按墙上时钟节拍异步推进仿真直到满足任一停止条件。

每步统计调度滞后与错过截止时间次数，按任务模式与溢出策略调度到期任务，并尽力对齐 `ctx.dt` 的实时节拍；退出时取消尚未完成的任务。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>duration</code> | <code>float \| None</code> | <code>None</code> | 仿真时长上限，单位秒；<code>None</code> 表示不限。 |
| <code>max_steps</code> | <code>int \| None</code> | <code>None</code> | 仿真步数上限；<code>None</code> 表示不限。 |
| <code>stop_when</code> | <code>StopWhen \| None</code> | <code>None</code> | 接收上下文、返回是否停止的回调；<code>None</code> 表示不检查。 |

**返回**

| 类型                              | 说明                                     |
| --------------------------------- | ---------------------------------------- |
| <code>dict[str, LoopStats]</code> | 任务名到 <code>LoopStats</code> 的映射。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/loop/runner.py:219`

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/loop/runner.py:180`

<a id="taskmode"></a>

### `TaskMode`

```python
class TaskMode(str, Enum)
```

循环任务的执行模式。

<a id="taskmode-blocking"></a>

#### `BLOCKING`

```python
BLOCKING = 'blocking'
```

阻塞执行：循环等待任务完成后再推进。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/loop/task.py:19`

<a id="taskmode-background"></a>

#### `BACKGROUND`

```python
BACKGROUND = 'background'
```

后台执行：任务交给后台调度，按溢出策略决定等待、跳过或并发。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/loop/task.py:22`

<a id="taskmode-detached"></a>

#### `DETACHED`

```python
DETACHED = 'detached'
```

分离执行：同样交给后台调度路径处理。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/loop/task.py:25`

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/loop/task.py:16`

<a id="overrunpolicy"></a>

### `OverrunPolicy`

```python
class OverrunPolicy(str, Enum)
```

任务上一次运行未完成时的处理策略。

<a id="overrunpolicy-block"></a>

#### `BLOCK`

```python
BLOCK = 'block'
```

阻塞等待上一次运行完成后再启动。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/loop/task.py:32`

<a id="overrunpolicy-skip"></a>

#### `SKIP`

```python
SKIP = 'skip'
```

跳过本次调度并计入跳过次数。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/loop/task.py:35`

<a id="overrunpolicy-cancel_previous"></a>

#### `CANCEL_PREVIOUS`

```python
CANCEL_PREVIOUS = 'cancel_previous'
```

取消上一次仍在运行的任务再启动。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/loop/task.py:38`

<a id="overrunpolicy-queue_latest"></a>

#### `QUEUE_LATEST`

```python
QUEUE_LATEST = 'queue_latest'
```

只保留最新一次待执行请求，合并中间请求。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/loop/task.py:41`

<a id="overrunpolicy-allow_overlap"></a>

#### `ALLOW_OVERLAP`

```python
ALLOW_OVERLAP = 'allow_overlap'
```

允许上一次运行继续并并发启动新实例。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/loop/task.py:44`

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/loop/task.py:29`

<a id="loopstats"></a>

### `LoopStats`

```python
class LoopStats(runs: int = 0, skipped: int = 0, cancelled: int = 0, queued_latest: int = 0, overlaps: int = 0, missed_deadlines: int = 0, last_runtime_s: float = 0.0, max_runtime_s: float = 0.0, max_lag_s: float = 0.0, last_started_time: float | None = None, last_finished_time: float | None = None)
```

单个循环任务的运行统计。

<a id="loopstats-runs"></a>

#### `runs`

```python
runs: int = 0
```

已完成运行的次数。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/loop/task.py:63`

<a id="loopstats-skipped"></a>

#### `skipped`

```python
skipped: int = 0
```

因 `skip` 策略被跳过的调度次数。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/loop/task.py:66`

<a id="loopstats-cancelled"></a>

#### `cancelled`

```python
cancelled: int = 0
```

因 `cancel_previous` 策略被取消的运行次数。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/loop/task.py:69`

<a id="loopstats-queued_latest"></a>

#### `queued_latest`

```python
queued_latest: int = 0
```

因 `queue_latest` 策略被合并为最新一次的次数。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/loop/task.py:72`

<a id="loopstats-overlaps"></a>

#### `overlaps`

```python
overlaps: int = 0
```

因 `allow_overlap` 策略产生的并发运行次数。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/loop/task.py:75`

<a id="loopstats-missed_deadlines"></a>

#### `missed_deadlines`

```python
missed_deadlines: int = 0
```

调度滞后超过 `dt` 的累计次数。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/loop/task.py:78`

<a id="loopstats-last_runtime_s"></a>

#### `last_runtime_s`

```python
last_runtime_s: float = 0.0
```

最近一次运行耗时，单位秒。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/loop/task.py:81`

<a id="loopstats-max_runtime_s"></a>

#### `max_runtime_s`

```python
max_runtime_s: float = 0.0
```

单次运行的最大耗时，单位秒。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/loop/task.py:84`

<a id="loopstats-max_lag_s"></a>

#### `max_lag_s`

```python
max_lag_s: float = 0.0
```

观察到的最大的调度滞后，单位秒。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/loop/task.py:87`

<a id="loopstats-last_started_time"></a>

#### `last_started_time`

```python
last_started_time: float | None = None
```

最近一次运行的墙上时钟开始时间，单位秒；未运行为 `None`。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/loop/task.py:90`

<a id="loopstats-last_finished_time"></a>

#### `last_finished_time`

```python
last_finished_time: float | None = None
```

最近一次运行的墙上时钟结束时间，单位秒；未运行为 `None`。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/loop/task.py:93`

<a id="loopstats-__init__"></a>

#### `__init__`

```python
def __init__(runs: int = 0, skipped: int = 0, cancelled: int = 0, queued_latest: int = 0, overlaps: int = 0, missed_deadlines: int = 0, last_runtime_s: float = 0.0, max_runtime_s: float = 0.0, max_lag_s: float = 0.0, last_started_time: float | None = None, last_finished_time: float | None = None) -> None
```

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/loop/task.py`

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/loop/task.py:59`

<a id="make_discrete_model_task"></a>

### `make_discrete_model_task`

```python
def make_discrete_model_task(model: _DiscreteModel[ValueT], *, name: str = 'model', rate_hz: float, x_key: str = 'x', xd_key: str = 'xd', u_key: str = 'u', p_key: str = 'p', y_key: str = 'y', effects_key: str = 'effects', stage: str = 'dynamics', order: int = 0, wait_for: tuple[str, ...] = ()) -> LoopTask
```

构造每次调用推进一次离散模型的循环任务。

回调从 `ctx.state` 按键取出 `x`、`xd`、`u`、`p`，调用 `model.discrete_fn`，再把返回的 `x`、`xd`、`y`、`effects` 写回 `ctx.state`。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>model</code> | <code>_DiscreteModel[ValueT]</code> | <code>—</code> | 提供 <code>discrete_fn</code> 的已编译模型。 |
| <code>name</code> | <code>str</code> | <code>'model'</code> | 任务名称，默认 <code>model</code>。 |
| <code>rate_hz</code> | <code>float</code> | <code>—</code> | 任务执行速率，单位赫兹。 |
| <code>x_key</code> | <code>str</code> | <code>'x'</code> | <code>ctx.state</code> 中连续状态的键，默认 <code>x</code>。 |
| <code>xd_key</code> | <code>str</code> | <code>'xd'</code> | <code>ctx.state</code> 中离散状态的键，默认 <code>xd</code>。 |
| <code>u_key</code> | <code>str</code> | <code>'u'</code> | <code>ctx.state</code> 中输入的键，默认 <code>u</code>。 |
| <code>p_key</code> | <code>str</code> | <code>'p'</code> | <code>ctx.state</code> 中参数的键，默认 <code>p</code>。 |
| <code>y_key</code> | <code>str</code> | <code>'y'</code> | <code>ctx.state</code> 中输出的键，默认 <code>y</code>。 |
| <code>effects_key</code> | <code>str</code> | <code>'effects'</code> | <code>ctx.state</code> 中效果量的键，默认 <code>effects</code>。 |
| <code>stage</code> | <code>str</code> | <code>'dynamics'</code> | 任务所属阶段，默认 <code>dynamics</code>。 |
| <code>order</code> | <code>int</code> | <code>0</code> | 同阶段内的排序键，默认 0。 |
| <code>wait_for</code> | <code>tuple[str, ...]</code> | <code>()</code> | 需要先完成的任务名序列，默认空元组。 |

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>LoopTask</code> | 可用于 <code>SyncLoop</code> 或 <code>AsyncRealtimeLoop</code> 的 <code>LoopTask</code>。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/loop/helpers.py:21`

<a id="run_async_realtime"></a>

### `run_async_realtime`

```python
def run_async_realtime(ctx: SimulationContext, tasks: Sequence[LoopTask], *, duration: float | None = None, max_steps: int | None = None, stop_when: StopWhen | None = None, stage_order: Sequence[str] | None = None) -> dict[str, LoopStats]
```

用 `AsyncRealtimeLoop` 一次性运行软实时的异步仿真。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>ctx</code> | <code>SimulationContext</code> | <code>—</code> | 循环共享的仿真上下文。 |
| <code>tasks</code> | <code>Sequence[LoopTask]</code> | <code>—</code> | 待调度的任务序列。 |
| <code>duration</code> | <code>float \| None</code> | <code>None</code> | 仿真时长上限，单位秒；<code>None</code> 表示不限。 |
| <code>max_steps</code> | <code>int \| None</code> | <code>None</code> | 仿真步数上限；<code>None</code> 表示不限。 |
| <code>stop_when</code> | <code>StopWhen \| None</code> | <code>None</code> | 接收上下文、返回是否停止的回调；<code>None</code> 表示不检查。 |
| <code>stage_order</code> | <code>Sequence[str] \| None</code> | <code>None</code> | 阶段顺序；<code>None</code> 使用 <code>DEFAULT_STAGE_ORDER</code>。 |

**返回**

| 类型                              | 说明                                     |
| --------------------------------- | ---------------------------------------- |
| <code>dict[str, LoopStats]</code> | 任务名到 <code>LoopStats</code> 的映射。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/loop/runner.py:420`

<a id="run_sync"></a>

### `run_sync`

```python
def run_sync(ctx: SimulationContext, tasks: Sequence[LoopTask], *, duration: float | None = None, max_steps: int | None = None, stop_when: StopWhen | None = None, timeout_wall_s: float | None = None, stage_order: Sequence[str] | None = None) -> dict[str, LoopStats]
```

用 `SyncLoop` 一次性运行同步仿真。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>ctx</code> | <code>SimulationContext</code> | <code>—</code> | 循环共享的仿真上下文。 |
| <code>tasks</code> | <code>Sequence[LoopTask]</code> | <code>—</code> | 待调度的任务序列。 |
| <code>duration</code> | <code>float \| None</code> | <code>None</code> | 仿真时长上限，单位秒；<code>None</code> 表示不限。 |
| <code>max_steps</code> | <code>int \| None</code> | <code>None</code> | 仿真步数上限；<code>None</code> 表示不限。 |
| <code>stop_when</code> | <code>StopWhen \| None</code> | <code>None</code> | 接收上下文、返回是否停止的回调；<code>None</code> 表示不检查。 |
| <code>timeout_wall_s</code> | <code>float \| None</code> | <code>None</code> | 墙上时钟运行上限，单位秒；<code>None</code> 表示不限。 |
| <code>stage_order</code> | <code>Sequence[str] \| None</code> | <code>None</code> | 阶段顺序；<code>None</code> 使用 <code>DEFAULT_STAGE_ORDER</code>。 |

**返回**

| 类型                              | 说明                                     |
| --------------------------------- | ---------------------------------------- |
| <code>dict[str, LoopStats]</code> | 任务名到 <code>LoopStats</code> 的映射。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/loop/runner.py:388`

## 签名类型说明

以下别名用于解释参数与返回值，不是本包的公开导出对象。

| 内部别名 | 类型定义 |
| --- | --- |
| <code>StopWhen</code> | <code>type StopWhen = Callable[[SimulationContext], bool]</code> |
