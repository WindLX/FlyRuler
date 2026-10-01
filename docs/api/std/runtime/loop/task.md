# fly_ruler_std.runtime.loop.task

> 本页由 `docs/scripts/gen_api_reference.py` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

仿真循环的任务描述与统计数据结构。

循环任务由名称、回调、速率、阶段与溢出策略共同定义，`LoopStats` 记录单个任务的运行统计。

## 公开成员

| 名称                                          | 类型     | 定义位置 |
| --------------------------------------------- | -------- | -------- |
| [`TaskMode`](#taskmode)                       | 类       | 本页     |
| [`OverrunPolicy`](#overrunpolicy)             | 类       | 本页     |
| [`TaskFn`](#taskfn)                           | 类型别名 | 本页     |
| [`DEFAULT_STAGE_ORDER`](#default_stage_order) | 属性     | 本页     |
| [`LoopStats`](#loopstats)                     | 类       | 本页     |
| [`LoopTask`](#looptask)                       | 类       | 本页     |

## 定义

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

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/loop/task.py:20`

<a id="taskmode-background"></a>

#### `BACKGROUND`

```python
BACKGROUND = 'background'
```

后台执行：任务交给后台调度，按溢出策略决定等待、跳过或并发。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/loop/task.py:23`

<a id="taskmode-detached"></a>

#### `DETACHED`

```python
DETACHED = 'detached'
```

分离执行：同样交给后台调度路径处理。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/loop/task.py:26`

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/loop/task.py:17`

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

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/loop/task.py:33`

<a id="overrunpolicy-skip"></a>

#### `SKIP`

```python
SKIP = 'skip'
```

跳过本次调度并计入跳过次数。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/loop/task.py:36`

<a id="overrunpolicy-cancel_previous"></a>

#### `CANCEL_PREVIOUS`

```python
CANCEL_PREVIOUS = 'cancel_previous'
```

取消上一次仍在运行的任务再启动。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/loop/task.py:39`

<a id="overrunpolicy-queue_latest"></a>

#### `QUEUE_LATEST`

```python
QUEUE_LATEST = 'queue_latest'
```

只保留最新一次待执行请求，合并中间请求。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/loop/task.py:42`

<a id="overrunpolicy-allow_overlap"></a>

#### `ALLOW_OVERLAP`

```python
ALLOW_OVERLAP = 'allow_overlap'
```

允许上一次运行继续并并发启动新实例。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/loop/task.py:45`

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/loop/task.py:30`

<a id="taskfn"></a>

### `TaskFn`

```python
type TaskFn = Callable[[SimulationContext], Any | Awaitable[Any]]
```

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/loop/task.py:49`

<a id="default_stage_order"></a>

### `DEFAULT_STAGE_ORDER`

```python
DEFAULT_STAGE_ORDER: tuple[str, ...] = ('input', 'control', 'dynamics', 'sensor', 'io', 'record')
```

默认任务阶段顺序，用于在未显式给出阶段表时排序。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/loop/task.py:51`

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

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/loop/task.py:66`

<a id="loopstats-skipped"></a>

#### `skipped`

```python
skipped: int = 0
```

因 `skip` 策略被跳过的调度次数。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/loop/task.py:69`

<a id="loopstats-cancelled"></a>

#### `cancelled`

```python
cancelled: int = 0
```

因 `cancel_previous` 策略被取消的运行次数。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/loop/task.py:72`

<a id="loopstats-queued_latest"></a>

#### `queued_latest`

```python
queued_latest: int = 0
```

因 `queue_latest` 策略被合并为最新一次的次数。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/loop/task.py:75`

<a id="loopstats-overlaps"></a>

#### `overlaps`

```python
overlaps: int = 0
```

因 `allow_overlap` 策略产生的并发运行次数。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/loop/task.py:78`

<a id="loopstats-missed_deadlines"></a>

#### `missed_deadlines`

```python
missed_deadlines: int = 0
```

调度滞后超过 `dt` 的累计次数。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/loop/task.py:81`

<a id="loopstats-last_runtime_s"></a>

#### `last_runtime_s`

```python
last_runtime_s: float = 0.0
```

最近一次运行耗时，单位秒。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/loop/task.py:84`

<a id="loopstats-max_runtime_s"></a>

#### `max_runtime_s`

```python
max_runtime_s: float = 0.0
```

单次运行的最大耗时，单位秒。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/loop/task.py:87`

<a id="loopstats-max_lag_s"></a>

#### `max_lag_s`

```python
max_lag_s: float = 0.0
```

观察到的最大的调度滞后，单位秒。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/loop/task.py:90`

<a id="loopstats-last_started_time"></a>

#### `last_started_time`

```python
last_started_time: float | None = None
```

最近一次运行的墙上时钟开始时间，单位秒；未运行为 `None`。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/loop/task.py:93`

<a id="loopstats-last_finished_time"></a>

#### `last_finished_time`

```python
last_finished_time: float | None = None
```

最近一次运行的墙上时钟结束时间，单位秒；未运行为 `None`。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/loop/task.py:96`

<a id="loopstats-record_runtime"></a>

#### `record_runtime`

```python
def record_runtime(runtime_s: float) -> None
```

登记一次运行耗时并更新计数与最大值。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>runtime_s</code> | <code>float</code> | <code>—</code> | 本次运行耗时，单位秒。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/loop/task.py:99`

<a id="loopstats-__init__"></a>

#### `__init__`

```python
def __init__(runs: int = 0, skipped: int = 0, cancelled: int = 0, queued_latest: int = 0, overlaps: int = 0, missed_deadlines: int = 0, last_runtime_s: float = 0.0, max_runtime_s: float = 0.0, max_lag_s: float = 0.0, last_started_time: float | None = None, last_finished_time: float | None = None) -> None
```

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/loop/task.py`

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/loop/task.py:62`

<a id="looptask"></a>

### `LoopTask`

```python
class LoopTask(name: str, fn: TaskFn, rate_hz: float, stage: str = 'dynamics', order: int = 0, wait_for: Sequence[str] = tuple(), mode: TaskMode = TaskMode.BLOCKING, overrun: OverrunPolicy = OverrunPolicy.BLOCK, enabled: bool = True)
```

由运行时循环调度的用户任务。

<a id="looptask-name"></a>

#### `name`

```python
name: str
```

任务唯一名称，同一循环内不可重复。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/loop/task.py:114`

<a id="looptask-fn"></a>

#### `fn`

```python
fn: TaskFn
```

任务回调，接收 `SimulationContext`，可为同步或异步函数。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/loop/task.py:117`

<a id="looptask-rate_hz"></a>

#### `rate_hz`

```python
rate_hz: float
```

任务执行速率，单位赫兹，必须为正。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/loop/task.py:120`

<a id="looptask-stage"></a>

#### `stage`

```python
stage: str = 'dynamics'
```

任务所属阶段，用于阶段顺序排序，默认 `dynamics`。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/loop/task.py:123`

<a id="looptask-order"></a>

#### `order`

```python
order: int = 0
```

同阶段内的排序键，默认 0。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/loop/task.py:126`

<a id="looptask-wait_for"></a>

#### `wait_for`

```python
wait_for: Sequence[str] = field(default_factory=tuple)
```

需要先完成的任务名序列，默认空。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/loop/task.py:129`

<a id="looptask-mode"></a>

#### `mode`

```python
mode: TaskMode = TaskMode.BLOCKING
```

执行模式，默认 `TaskMode.BLOCKING`。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/loop/task.py:132`

<a id="looptask-overrun"></a>

#### `overrun`

```python
overrun: OverrunPolicy = OverrunPolicy.BLOCK
```

任务溢出策略，默认 `OverrunPolicy.BLOCK`。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/loop/task.py:135`

<a id="looptask-enabled"></a>

#### `enabled`

```python
enabled: bool = True
```

是否参与调度，默认 `True`。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/loop/task.py:138`

<a id="looptask-__init__"></a>

#### `__init__`

```python
def __init__(name: str, fn: TaskFn, rate_hz: float, stage: str = 'dynamics', order: int = 0, wait_for: Sequence[str] = tuple(), mode: TaskMode = TaskMode.BLOCKING, overrun: OverrunPolicy = OverrunPolicy.BLOCK, enabled: bool = True) -> None
```

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/loop/task.py`

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/loop/task.py:110`
