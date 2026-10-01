# fr_gtm.stick_input

> 本页由 `docs/scripts/gen_api_reference.py` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

手柄轴输入归一化与主动侧杆/T16000 合并助手。

## 公开成员

| 名称 | 类型 | 定义位置 |
| --- | --- | --- |
| [`STICK_VISUAL_MODEL_ID`](#stick_visual_model_id) | 属性 | 本页 |
| [`StickAxes`](#stickaxes) | 类 | 本页 |
| [`ActiveAxisTelemetry`](#activeaxistelemetry) | 类 | 本页 |
| [`ActiveStickTelemetry`](#activesticktelemetry) | 类 | 本页 |
| [`ActiveSidestickState`](#activesidestickstate) | 类 | 本页 |
| [`merge_active_sidestick_axes`](#merge_active_sidestick_axes) | 函数 | 本页 |

## 定义

<a id="stick_visual_model_id"></a>

### `STICK_VISUAL_MODEL_ID`

```python
STICK_VISUAL_MODEL_ID = 'boeing_737_800'
```

三维视图中使用的机型标识，与可视化资产目录同名。

实现位置：`models/fr_gtm/src/fr_gtm/stick_input.py:6`

<a id="stickaxes"></a>

### `StickAxes`

```python
class StickAxes(roll: float = 0.0, pitch: float = 0.0, yaw: float = 0.0, throttle: float | None = None)
```

归一化手柄轴输入。

**属性**

| 名称 | 类型 | 说明 |
| --- | --- | --- |
| <code>roll</code> | <code>float</code> | 滚转轴，范围 [-1, 1]。 |
| <code>pitch</code> | <code>float</code> | 俯仰轴，范围 [-1, 1]。 |
| <code>yaw</code> | <code>float</code> | 偏航轴，范围 [-1, 1]。 |
| <code>throttle</code> | <code>float \| None</code> | 油门轴；为 <code>None</code> 时表示该轴未提供。 |

<a id="stickaxes-roll"></a>

#### `roll`

```python
roll: float = 0.0
```

实现位置：`models/fr_gtm/src/fr_gtm/stick_input.py:21`

<a id="stickaxes-pitch"></a>

#### `pitch`

```python
pitch: float = 0.0
```

实现位置：`models/fr_gtm/src/fr_gtm/stick_input.py:22`

<a id="stickaxes-yaw"></a>

#### `yaw`

```python
yaw: float = 0.0
```

实现位置：`models/fr_gtm/src/fr_gtm/stick_input.py:23`

<a id="stickaxes-throttle"></a>

#### `throttle`

```python
throttle: float | None = None
```

实现位置：`models/fr_gtm/src/fr_gtm/stick_input.py:24`

<a id="stickaxes-__init__"></a>

#### `__init__`

```python
def __init__(roll: float = 0.0, pitch: float = 0.0, yaw: float = 0.0, throttle: float | None = None) -> None
```

实现位置：`models/fr_gtm/src/fr_gtm/stick_input.py`

实现位置：`models/fr_gtm/src/fr_gtm/stick_input.py:10`

<a id="activeaxistelemetry"></a>

### `ActiveAxisTelemetry`

```python
class ActiveAxisTelemetry(Protocol)
```

主动侧杆单个轴的遥测读数。

<a id="activeaxistelemetry-position_rad"></a>

#### `position_rad`

```python
position_rad: float
```

轴位置，单位 rad。

实现位置：`models/fr_gtm/src/fr_gtm/stick_input.py:31`

实现位置：`models/fr_gtm/src/fr_gtm/stick_input.py:27`

<a id="activesticktelemetry"></a>

### `ActiveStickTelemetry`

```python
class ActiveStickTelemetry(Protocol)
```

主动侧杆单根手柄的滚转与俯仰遥测。

<a id="activesticktelemetry-roll"></a>

#### `roll`

```python
roll: ActiveAxisTelemetry
```

滚转轴遥测。

实现位置：`models/fr_gtm/src/fr_gtm/stick_input.py:40`

<a id="activesticktelemetry-pitch"></a>

#### `pitch`

```python
pitch: ActiveAxisTelemetry
```

俯仰轴遥测。

实现位置：`models/fr_gtm/src/fr_gtm/stick_input.py:45`

实现位置：`models/fr_gtm/src/fr_gtm/stick_input.py:36`

<a id="activesidestickstate"></a>

### `ActiveSidestickState`

```python
class ActiveSidestickState(Protocol)
```

主动侧杆设备的连接状态与两根手柄遥测。

<a id="activesidestickstate-stick_1"></a>

#### `stick_1`

```python
stick_1: ActiveStickTelemetry
```

1 号手柄遥测。

实现位置：`models/fr_gtm/src/fr_gtm/stick_input.py:54`

<a id="activesidestickstate-stick_2"></a>

#### `stick_2`

```python
stick_2: ActiveStickTelemetry
```

2 号手柄遥测。

实现位置：`models/fr_gtm/src/fr_gtm/stick_input.py:59`

<a id="activesidestickstate-connected"></a>

#### `connected`

```python
connected: bool
```

设备是否已连接。

实现位置：`models/fr_gtm/src/fr_gtm/stick_input.py:64`

<a id="activesidestickstate-stale"></a>

#### `stale`

```python
stale: bool
```

遥测数据是否已过期。

实现位置：`models/fr_gtm/src/fr_gtm/stick_input.py:69`

实现位置：`models/fr_gtm/src/fr_gtm/stick_input.py:50`

<a id="merge_active_sidestick_axes"></a>

### `merge_active_sidestick_axes`

```python
def merge_active_sidestick_axes(t16000_axes: StickAxes, active_state: ActiveSidestickState | None, *, stick_index: int, roll_limit_rad: float, pitch_limit_rad: float) -> StickAxes
```

用主动侧杆的滚转/俯仰，同时保留 T16000 的偏航/油门。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>t16000_axes</code> | <code>StickAxes</code> | <code>—</code> | T16000 手柄的归一化轴输入，提供偏航与油门。 |
| <code>active_state</code> | <code>ActiveSidestickState \| None</code> | <code>—</code> | 主动侧杆状态；为 <code>None</code>、未连接或数据过期时只回退到 T16000 的偏航与油门。 |
| <code>stick_index</code> | <code>int</code> | <code>—</code> | 选择主动侧杆 1 或 2，取值只能是 1 或 2。 |
| <code>roll_limit_rad</code> | <code>float</code> | <code>—</code> | 滚转轴满量程对应的杆位移，单位 rad，用于归一化。 |
| <code>pitch_limit_rad</code> | <code>float</code> | <code>—</code> | 俯仰轴满量程对应的杆位移，单位 rad，用于归一化。 |

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>StickAxes</code> | 滚转/俯仰来自主动侧杆并限幅到 [-1, 1]，偏航/油门来自 T16000。 |

> [!NOTE]
>
> 仅当 `active_state` 已连接且数据未过期时读取主动侧杆；此时忽略 `t16000_axes.roll` 与 `t16000_axes.pitch`。

实现位置：`models/fr_gtm/src/fr_gtm/stick_input.py:74`
