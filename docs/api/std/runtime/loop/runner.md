# fly_ruler_std.runtime.loop.runner

> 本页由 `docs/scripts/gen_api_reference.py` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

定步长仿真循环：确定性同步循环与 asyncio 软实时循环。

`SyncLoop` 按排序后的任务顺序逐步推进；`AsyncRealtimeLoop` 按墙上时钟节拍尽力对齐实时，并按各任务的溢出策略调度。`run_sync` 与 `run_async_realtime` 是两者的快捷入口。

## 公开成员

| 名称                                        | 类型     | 定义位置 |
| ------------------------------------------- | -------- | -------- |
| [`StopWhen`](#stopwhen)                     | 类型别名 | 本页     |
| [`SyncLoop`](#syncloop)                     | 类       | 本页     |
| [`AsyncRealtimeLoop`](#asyncrealtimeloop)   | 类       | 本页     |
| [`run_sync`](#run_sync)                     | 函数     | 本页     |
| [`run_async_realtime`](#run_async_realtime) | 函数     | 本页     |

## 定义

<a id="stopwhen"></a>

### `StopWhen`

```python
type StopWhen = Callable[[SimulationContext], bool]
```

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/loop/runner.py:20`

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

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/loop/runner.py:77`

<a id="syncloop-ctx"></a>

#### `ctx`

```python
ctx = ctx
```

循环共享的仿真上下文。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/loop/runner.py:96`

<a id="syncloop-tasks"></a>

#### `tasks`

```python
tasks = ordered
```

按阶段、顺序与名称排序后的任务列表。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/loop/runner.py:98`

<a id="syncloop-stats"></a>

#### `stats`

```python
stats = {task.name: LoopStats() for task in ordered}
```

任务名到运行统计 `LoopStats` 的映射。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/loop/runner.py:100`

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

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/loop/runner.py:103`

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/loop/runner.py:74`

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

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/loop/runner.py:178`

<a id="asyncrealtimeloop-ctx"></a>

#### `ctx`

```python
ctx = ctx
```

循环共享的仿真上下文。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/loop/runner.py:197`

<a id="asyncrealtimeloop-tasks"></a>

#### `tasks`

```python
tasks = ordered
```

按阶段、顺序与名称排序后的任务列表。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/loop/runner.py:199`

<a id="asyncrealtimeloop-stats"></a>

#### `stats`

```python
stats: dict[str, LoopStats]
```

任务名到运行统计 `LoopStats` 的映射。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/loop/runner.py:210`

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

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/loop/runner.py:214`

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/loop/runner.py:175`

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

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/loop/runner.py:376`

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

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/loop/runner.py:408`
