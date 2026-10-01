# fly_ruler_std.runtime.loop.context

> 本页由 `docs/scripts/gen_api_reference.py` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

仿真循环任务间共享的上下文对象。

上下文刻意保持小而透明：模型状态放在 `state`，临时消息与诊断放在 `data`。

## 公开成员

| 名称                                      | 类型 | 定义位置 |
| ----------------------------------------- | ---- | -------- |
| [`SimulationContext`](#simulationcontext) | 类   | 本页     |

## 定义

<a id="simulationcontext"></a>

### `SimulationContext`

```python
class SimulationContext(dt: float, time: float = 0.0, step: int = 0, wall_time: float = time_module.monotonic(), state: dict[str, Any] = dict(), data: dict[str, Any] = dict(), running: bool = True, stop_reason: str | None = None)
```

仿真循环任务间共享的可变上下文。

<a id="simulationcontext-dt"></a>

#### `dt`

```python
dt: float
```

固定仿真步长，单位秒，必须为正。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/loop/context.py:17`

<a id="simulationcontext-time"></a>

#### `time`

```python
time: float = 0.0
```

当前仿真时间，单位秒。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/loop/context.py:20`

<a id="simulationcontext-step"></a>

#### `step`

```python
step: int = 0
```

已完成的仿真步数。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/loop/context.py:23`

<a id="simulationcontext-wall_time"></a>

#### `wall_time`

```python
wall_time: float = field(default_factory=time_module.monotonic)
```

最近一次推进时的墙上时钟时间，单位秒，取自 `time.monotonic`。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/loop/context.py:26`

<a id="simulationcontext-state"></a>

#### `state`

```python
state: dict[str, Any] = field(default_factory=dict)
```

任务间共享的模型状态，按用户约定的键存取。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/loop/context.py:29`

<a id="simulationcontext-data"></a>

#### `data`

```python
data: dict[str, Any] = field(default_factory=dict)
```

任务间共享的临时消息与诊断数据。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/loop/context.py:32`

<a id="simulationcontext-running"></a>

#### `running`

```python
running: bool = True
```

循环是否继续运行；`request_stop` 会将其置为 `False`。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/loop/context.py:35`

<a id="simulationcontext-stop_reason"></a>

#### `stop_reason`

```python
stop_reason: str | None = None
```

请求停止时记录的原因；未请求停止为 `None`。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/loop/context.py:38`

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
def __init__(dt: float, time: float = 0.0, step: int = 0, wall_time: float = time_module.monotonic(), state: dict[str, Any] = dict(), data: dict[str, Any] = dict(), running: bool = True, stop_reason: str | None = None) -> None
```

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/loop/context.py`

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/loop/context.py:13`
