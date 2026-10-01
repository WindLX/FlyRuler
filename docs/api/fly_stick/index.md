# fly_stick

> 本页由 `docs/scripts/gen_api_reference.py` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

FlyStick：Linux evdev 操纵杆与主动侧杆的 Python 接口。

对 Rust/PyO3 扩展 `fly_stick._core` 的公开类型与函数做统一导出，包括设备枚举与状态读取、TOML 设备描述、多设备状态池以及主动侧杆异步客户端。

## 公开成员

| 名称                                                      | 类型 | 定义位置 |
| --------------------------------------------------------- | ---- | -------- |
| [`DeviceButtonMode`](#devicebuttonmode)                   | 类   | 本页     |
| [`DeviceDescription`](#devicedescription)                 | 类   | 本页     |
| [`DeviceItem`](#deviceitem)                               | 类   | 本页     |
| [`ActiveSidestick`](#activesidestick)                     | 类   | 本页     |
| [`ActiveSidestickConfig`](#activesidestickconfig)         | 类   | 本页     |
| [`ActiveSidestickState`](#activesidestickstate)           | 类   | 本页     |
| [`JoystickInfo`](#joystickinfo)                           | 类   | 本页     |
| [`JoystickState`](#joystickstate)                         | 类   | 本页     |
| [`PyDevicePool`](#pydevicepool)                           | 类   | 本页     |
| [`PyJoystick`](#pyjoystick)                               | 类   | 本页     |
| [`SidestickAxisTelemetry`](#sidestickaxistelemetry)       | 类   | 本页     |
| [`SidestickStickTelemetry`](#sidesticksticktelemetry)     | 类   | 本页     |
| [`fetch_connected_joysticks`](#fetch_connected_joysticks) | 函数 | 本页     |

## 定义

<a id="devicebuttonmode"></a>

### `DeviceButtonMode`

```python
class DeviceButtonMode(mode: str)
```

`PyDevicePool` 的按键触发模式。

定义按键按下的两种登记方式：

- `trigger`：仅在按下的瞬间登记一次，随后立即复位；适合开火、触发事件等每次按下只执行一次的动作。
- `hold`：按住期间持续登记为按下；适合需要持续输入的交互。

模式在创建 `PyDevicePool` 时指定，决定输入处理期间按键事件的语义。

```python
from fly_stick import DeviceButtonMode

mode = DeviceButtonMode.trigger()
print(str(mode), mode == DeviceButtonMode.trigger())
```

**运算符**

| 运算符 | 方法 | 说明 |
| --- | --- | --- |
| <code>str()</code> | <code>**str**</code> | 返回 <code>"Trigger"</code> 或 <code>"Hold"</code>。 |
| <code>repr()</code> | <code>**repr**</code> | 返回 <code>DeviceButtonMode.Trigger</code> 形式的调试字符串。 |
| <code>==</code> | <code>**eq**</code> | 比较两个按键模式是否相同。 |

<a id="devicebuttonmode-__init__"></a>

#### `__init__`

```python
def __init__(mode: str) -> None
```

按字符串模式构造。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>mode</code> | <code>str</code> | <code>—</code> | 模式字符串，取值为 <code>"trigger"</code> 或 <code>"hold"</code>。 |

**异常**

| 类型 | 说明 |
| --- | --- |
| <code>ValueError</code> | <code>mode</code> 不是 <code>"trigger"</code> 或 <code>"hold"</code> 时抛出。 |

实现位置：`packages/fly_stick/src/fly_stick/_core.pyi:338`

<a id="devicebuttonmode-trigger"></a>

#### `trigger`

```python
def trigger() -> DeviceButtonMode
```

返回 `trigger` 模式。

**返回**

| 类型                          | 说明                            |
| ----------------------------- | ------------------------------- |
| <code>DeviceButtonMode</code> | <code>trigger</code> 模式常量。 |

实现位置：`packages/fly_stick/src/fly_stick/_core.pyi:349`

<a id="devicebuttonmode-hold"></a>

#### `hold`

```python
def hold() -> DeviceButtonMode
```

返回 `hold` 模式。

**返回**

| 类型                          | 说明                         |
| ----------------------------- | ---------------------------- |
| <code>DeviceButtonMode</code> | <code>hold</code> 模式常量。 |

实现位置：`packages/fly_stick/src/fly_stick/_core.pyi:357`

实现位置：`packages/fly_stick/src/fly_stick/_core.pyi:318`

<a id="devicedescription"></a>

### `DeviceDescription`

```python
class DeviceDescription(device_name: str | None = None, author: str | None = None, created: str | None = None, description: str | None = None, axes: list[DeviceItem] | None = None, buttons: list[DeviceItem] | None = None, hats: list[DeviceItem] | None = None)
```

完整描述一个操纵杆或手柄设备的输入布局。

保存设备元数据（名称、作者、创建日期、说明）以及全部输入元素（轴、按键、帽开关）。既可从 TOML 文件加载，也可据此构造初始 `JoystickState`。

**属性**

| 名称 | 类型 | 说明 |
| --- | --- | --- |
| <code>device_name</code> | <code>str</code> | 设备名称；未提供时默认为 <code>"Unknown Device"</code>。 |
| <code>author</code> | <code>str \| None</code> | 设备描述的作者。 |
| <code>created</code> | <code>str \| None</code> | 设备描述的创建日期或时间戳。 |
| <code>description</code> | <code>str \| None</code> | 设备详细说明。 |
| <code>axes</code> | <code>list[DeviceItem]</code> | 轴输入项列表。 |
| <code>buttons</code> | <code>list[DeviceItem]</code> | 按键输入项列表。 |
| <code>hats</code> | <code>list[DeviceItem]</code> | 帽开关（POV）输入项列表。 |

```python
from fly_stick import DeviceDescription

device = DeviceDescription.from_toml("devices/Thrustmaster/ta320.toml")
state = device.build_state()
print(device.device_name, sorted(state.axes))
```

<a id="devicedescription-device_name"></a>

#### `device_name`

```python
device_name: str
```

实现位置：`packages/fly_stick/src/fly_stick/_core.pyi:421`

<a id="devicedescription-author"></a>

#### `author`

```python
author: str | None
```

实现位置：`packages/fly_stick/src/fly_stick/_core.pyi:422`

<a id="devicedescription-created"></a>

#### `created`

```python
created: str | None
```

实现位置：`packages/fly_stick/src/fly_stick/_core.pyi:423`

<a id="devicedescription-description"></a>

#### `description`

```python
description: str | None
```

实现位置：`packages/fly_stick/src/fly_stick/_core.pyi:424`

<a id="devicedescription-axes"></a>

#### `axes`

```python
axes: list[DeviceItem]
```

实现位置：`packages/fly_stick/src/fly_stick/_core.pyi:425`

<a id="devicedescription-buttons"></a>

#### `buttons`

```python
buttons: list[DeviceItem]
```

实现位置：`packages/fly_stick/src/fly_stick/_core.pyi:426`

<a id="devicedescription-hats"></a>

#### `hats`

```python
hats: list[DeviceItem]
```

实现位置：`packages/fly_stick/src/fly_stick/_core.pyi:427`

<a id="devicedescription-__init__"></a>

#### `__init__`

```python
def __init__(device_name: str | None = None, author: str | None = None, created: str | None = None, description: str | None = None, axes: list[DeviceItem] | None = None, buttons: list[DeviceItem] | None = None, hats: list[DeviceItem] | None = None) -> None
```

构造设备描述。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>device_name</code> | <code>str \| None</code> | <code>None</code> | 设备名称；为 <code>None</code> 时使用 <code>"Unknown Device"</code>。 |
| <code>author</code> | <code>str \| None</code> | <code>None</code> | 作者。 |
| <code>created</code> | <code>str \| None</code> | <code>None</code> | 创建日期或时间戳。 |
| <code>description</code> | <code>str \| None</code> | <code>None</code> | 设备详细说明。 |
| <code>axes</code> | <code>list[DeviceItem] \| None</code> | <code>None</code> | 轴输入项；为 <code>None</code> 时使用空列表。 |
| <code>buttons</code> | <code>list[DeviceItem] \| None</code> | <code>None</code> | 按键输入项；为 <code>None</code> 时使用空列表。 |
| <code>hats</code> | <code>list[DeviceItem] \| None</code> | <code>None</code> | 帽开关输入项；为 <code>None</code> 时使用空列表。 |

实现位置：`packages/fly_stick/src/fly_stick/_core.pyi:429`

<a id="devicedescription-from_toml"></a>

#### `from_toml`

```python
def from_toml(toml_file: str) -> DeviceDescription
```

从 TOML 文件加载设备描述。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>toml_file</code> | <code>str</code> | <code>—</code> | TOML 配置文件路径。 |

**返回**

| 类型                           | 说明                 |
| ------------------------------ | -------------------- |
| <code>DeviceDescription</code> | 解析得到的设备描述。 |

**异常**

| 类型                    | 说明                                |
| ----------------------- | ----------------------------------- |
| <code>OSError</code>    | 读取文件失败时抛出。                |
| <code>ValueError</code> | TOML 内容无法解析为设备描述时抛出。 |

实现位置：`packages/fly_stick/src/fly_stick/_core.pyi:451`

<a id="devicedescription-build_state"></a>

#### `build_state`

```python
def build_state() -> JoystickState
```

按输入项构造初始状态。

所有轴、按键与帽开关都置零，用于在收到真实输入前占位。

**返回**

| 类型                       | 说明                                 |
| -------------------------- | ------------------------------------ |
| <code>JoystickState</code> | 含全部已声明输入项且数值为零的状态。 |

实现位置：`packages/fly_stick/src/fly_stick/_core.pyi:467`

实现位置：`packages/fly_stick/src/fly_stick/_core.pyi:395`

<a id="deviceitem"></a>

### `DeviceItem`

```python
class DeviceItem(code: int, alias: str | None = None)
```

设备输入项：硬件 code 与可选别名。

**属性**

| 名称 | 类型 | 说明 |
| --- | --- | --- |
| <code>code</code> | <code>int</code> | 硬件输入 code。 |
| <code>alias</code> | <code>str \| None</code> | 便于阅读的别名；为 <code>None</code> 时仅以 code 标识。 |

<a id="deviceitem-code"></a>

#### `code`

```python
code: int
```

实现位置：`packages/fly_stick/src/fly_stick/_core.pyi:383`

<a id="deviceitem-alias"></a>

#### `alias`

```python
alias: str | None
```

实现位置：`packages/fly_stick/src/fly_stick/_core.pyi:384`

<a id="deviceitem-__init__"></a>

#### `__init__`

```python
def __init__(code: int, alias: str | None = None) -> None
```

按 code 与可选别名构造输入项。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>code</code> | <code>int</code> | <code>—</code> | 硬件输入 code。 |
| <code>alias</code> | <code>str \| None</code> | <code>None</code> | 可选别名。 |

实现位置：`packages/fly_stick/src/fly_stick/_core.pyi:386`

实现位置：`packages/fly_stick/src/fly_stick/_core.pyi:375`

<a id="activesidestick"></a>

### `ActiveSidestick`

```python
class ActiveSidestick(config: ActiveSidestickConfig | None = None)
```

主动侧杆的异步客户端。

通过 UDP 与 Teensy 主动侧杆控制器通信：拉取两根杆的力反馈遥测状态，并下发迎角与舵面偏度，用于力耦合与自动驾驶状态回显。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>config</code> | <code>ActiveSidestickConfig \| None</code> | <code>None</code> | 通信配置；为 <code>None</code> 时使用各字段的默认值。 |

```python
import asyncio

from fly_stick import ActiveSidestick, ActiveSidestickConfig

async def main() -> None:
    config = ActiveSidestickConfig(teensy_host="30.30.30.6")
    sidestick = ActiveSidestick(config)
    await sidestick.start()
    try:
        state = await sidestick.fetch(timeout_seconds=1.0)
        print(state.stick_1.roll.position_rad)
    finally:
        await sidestick.stop()

asyncio.run(main())
```

<a id="activesidestick-__init__"></a>

#### `__init__`

```python
def __init__(config: ActiveSidestickConfig | None = None) -> None
```

记录配置，网络资源在 `start()` 中申请。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>config</code> | <code>ActiveSidestickConfig \| None</code> | <code>None</code> | 通信配置；为 <code>None</code> 时使用各字段的默认值。 |

实现位置：`packages/fly_stick/src/fly_stick/_core.pyi:128`

<a id="activesidestick-start"></a>

#### `start`

```python
def start() -> None
```

启动 UDP 收发循环。

绑定本地端口并开始接收遥测、发送指令；重复调用时直接返回。

**异常**

| 类型                      | 说明                                 |
| ------------------------- | ------------------------------------ |
| <code>OSError</code>      | 套接字绑定或目标地址解析失败时抛出。 |
| <code>ValueError</code>   | 配置参数或报文编码非法时抛出。       |
| <code>RuntimeError</code> | 连接不可用时抛出。                   |
| <code>TimeoutError</code> | 底层 I/O 超时时抛出。                |

实现位置：`packages/fly_stick/src/fly_stick/_core.pyi:135`

<a id="activesidestick-stop"></a>

#### `stop`

```python
def stop() -> None
```

停止 UDP 收发循环并释放套接字。

实现位置：`packages/fly_stick/src/fly_stick/_core.pyi:147`

<a id="activesidestick-fetch_nowait"></a>

#### `fetch_nowait`

```python
def fetch_nowait() -> ActiveSidestickState
```

立即返回最近一次遥测快照，不等待新数据。

**返回**

| 类型                              | 说明                 |
| --------------------------------- | -------------------- |
| <code>ActiveSidestickState</code> | 当前缓存的状态快照。 |

**异常**

| 类型                      | 说明                                   |
| ------------------------- | -------------------------------------- |
| <code>RuntimeError</code> | 尚未调用 <code>start()</code> 时抛出。 |

实现位置：`packages/fly_stick/src/fly_stick/_core.pyi:150`

<a id="activesidestick-fetch"></a>

#### `fetch`

```python
def fetch(timeout_seconds: float | None = None) -> ActiveSidestickState
```

等待并返回新的遥测状态。

若已收到过状态包，则立即返回当前快照，否则等待新状态或超时。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>timeout_seconds</code> | <code>float \| None</code> | <code>None</code> | 等待超时秒数；<code>None</code> 表示一直等待。 |

**返回**

| 类型                              | 说明             |
| --------------------------------- | ---------------- |
| <code>ActiveSidestickState</code> | 收到的状态快照。 |

**异常**

| 类型 | 说明 |
| --- | --- |
| <code>TimeoutError</code> | 超过 <code>timeout_seconds</code> 仍未收到状态包时抛出。 |
| <code>RuntimeError</code> | 尚未调用 <code>start()</code> 或连接不可用时抛出。 |
| <code>OSError</code> | 其他底层 I/O 错误。 |

实现位置：`packages/fly_stick/src/fly_stick/_core.pyi:160`

<a id="activesidestick-send_aircraft_state"></a>

#### `send_aircraft_state`

```python
def send_aircraft_state(aoa_rad: float, elevator_rad: float, aileron_rad: float) -> None
```

向主动侧杆下发当前迎角与舵面偏度。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>aoa_rad</code> | <code>float</code> | <code>—</code> | 迎角，单位弧度。 |
| <code>elevator_rad</code> | <code>float</code> | <code>—</code> | 升降舵偏度，单位弧度。 |
| <code>aileron_rad</code> | <code>float</code> | <code>—</code> | 副翼偏度，单位弧度。 |

**异常**

| 类型                      | 说明                                   |
| ------------------------- | -------------------------------------- |
| <code>RuntimeError</code> | 尚未调用 <code>start()</code> 时抛出。 |
| <code>OSError</code>      | 报文发送失败时抛出。                   |
| <code>ValueError</code>   | 报文编码失败时抛出。                   |

实现位置：`packages/fly_stick/src/fly_stick/_core.pyi:177`

<a id="activesidestick-running"></a>

#### `running`

```python
running: bool
```

UDP 收发循环是否正在运行。

实现位置：`packages/fly_stick/src/fly_stick/_core.pyi:194`

实现位置：`packages/fly_stick/src/fly_stick/_core.pyi:99`

<a id="activesidestickconfig"></a>

### `ActiveSidestickConfig`

```python
class ActiveSidestickConfig(bind_host: str = '0.0.0.0', teensy_host: str = '30.30.30.6', command_port: int = 5405, logic_port: int = 5406, state_port: int = 5407, stale_after_ms: int = 100)
```

主动侧杆的 UDP 通信与状态过期配置。

描述 `ActiveSidestick` 与 Teensy 主动侧杆控制器通信时使用的本地绑定地址、目标主机、各通道端口以及遥测状态的有效期。

**属性**

| 名称 | 类型 | 说明 |
| --- | --- | --- |
| <code>bind_host</code> | <code>str</code> | 本地 UDP 绑定地址。 |
| <code>teensy_host</code> | <code>str</code> | Teensy 主动侧杆控制器的目标主机地址。 |
| <code>command_port</code> | <code>int</code> | 指令通道的 UDP 端口。 |
| <code>logic_port</code> | <code>int</code> | 逻辑通道的 UDP 端口。 |
| <code>state_port</code> | <code>int</code> | 状态遥测通道的 UDP 端口。 |
| <code>stale_after_ms</code> | <code>int</code> | 遥测过期阈值（毫秒）；超过该时长未收到状态包即视为 过期。 |

<a id="activesidestickconfig-bind_host"></a>

#### `bind_host`

```python
bind_host: str
```

实现位置：`packages/fly_stick/src/fly_stick/_core.pyi:23`

<a id="activesidestickconfig-teensy_host"></a>

#### `teensy_host`

```python
teensy_host: str
```

实现位置：`packages/fly_stick/src/fly_stick/_core.pyi:24`

<a id="activesidestickconfig-command_port"></a>

#### `command_port`

```python
command_port: int
```

实现位置：`packages/fly_stick/src/fly_stick/_core.pyi:25`

<a id="activesidestickconfig-logic_port"></a>

#### `logic_port`

```python
logic_port: int
```

实现位置：`packages/fly_stick/src/fly_stick/_core.pyi:26`

<a id="activesidestickconfig-state_port"></a>

#### `state_port`

```python
state_port: int
```

实现位置：`packages/fly_stick/src/fly_stick/_core.pyi:27`

<a id="activesidestickconfig-stale_after_ms"></a>

#### `stale_after_ms`

```python
stale_after_ms: int
```

实现位置：`packages/fly_stick/src/fly_stick/_core.pyi:28`

<a id="activesidestickconfig-__init__"></a>

#### `__init__`

```python
def __init__(bind_host: str = '0.0.0.0', teensy_host: str = '30.30.30.6', command_port: int = 5405, logic_port: int = 5406, state_port: int = 5407, stale_after_ms: int = 100) -> None
```

构造通信配置。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>bind_host</code> | <code>str</code> | <code>'0.0.0.0'</code> | 本地 UDP 绑定地址。 |
| <code>teensy_host</code> | <code>str</code> | <code>'30.30.30.6'</code> | Teensy 主动侧杆控制器的目标主机地址。 |
| <code>command_port</code> | <code>int</code> | <code>5405</code> | 指令通道的 UDP 端口。 |
| <code>logic_port</code> | <code>int</code> | <code>5406</code> | 逻辑通道的 UDP 端口。 |
| <code>state_port</code> | <code>int</code> | <code>5407</code> | 状态遥测通道的 UDP 端口。 |
| <code>stale_after_ms</code> | <code>int</code> | <code>100</code> | 遥测过期阈值（毫秒），必须大于 0。 |

**异常**

| 类型                    | 说明                                          |
| ----------------------- | --------------------------------------------- |
| <code>ValueError</code> | <code>stale_after_ms</code> 不大于 0 时抛出。 |

实现位置：`packages/fly_stick/src/fly_stick/_core.pyi:30`

实现位置：`packages/fly_stick/src/fly_stick/_core.pyi:7`

<a id="activesidestickstate"></a>

### `ActiveSidestickState`

```python
class ActiveSidestickState
```

一次主动侧杆状态快照。

**属性**

| 名称 | 类型 | 说明 |
| --- | --- | --- |
| <code>stick_1</code> | <code>SidestickStickTelemetry</code> | 一号杆的遥测。 |
| <code>stick_2</code> | <code>SidestickStickTelemetry</code> | 二号杆的遥测。 |
| <code>ap_enabled</code> | <code>bool</code> | 自动驾驶是否启用。 |
| <code>active</code> | <code>bool</code> | 主动侧杆是否处于激活状态。 |
| <code>coupling_disconnected</code> | <code>bool</code> | 力耦合是否已断开。 |
| <code>connected</code> | <code>bool</code> | 是否已收到状态包且未过期。 |
| <code>stale</code> | <code>bool</code> | 是否超过 <code>stale_after_ms</code> 未收到状态包。 |

<a id="activesidestickstate-stick_1"></a>

#### `stick_1`

```python
stick_1: SidestickStickTelemetry
```

实现位置：`packages/fly_stick/src/fly_stick/_core.pyi:91`

<a id="activesidestickstate-stick_2"></a>

#### `stick_2`

```python
stick_2: SidestickStickTelemetry
```

实现位置：`packages/fly_stick/src/fly_stick/_core.pyi:92`

<a id="activesidestickstate-ap_enabled"></a>

#### `ap_enabled`

```python
ap_enabled: bool
```

实现位置：`packages/fly_stick/src/fly_stick/_core.pyi:93`

<a id="activesidestickstate-active"></a>

#### `active`

```python
active: bool
```

实现位置：`packages/fly_stick/src/fly_stick/_core.pyi:94`

<a id="activesidestickstate-coupling_disconnected"></a>

#### `coupling_disconnected`

```python
coupling_disconnected: bool
```

实现位置：`packages/fly_stick/src/fly_stick/_core.pyi:95`

<a id="activesidestickstate-connected"></a>

#### `connected`

```python
connected: bool
```

实现位置：`packages/fly_stick/src/fly_stick/_core.pyi:96`

<a id="activesidestickstate-stale"></a>

#### `stale`

```python
stale: bool
```

实现位置：`packages/fly_stick/src/fly_stick/_core.pyi:97`

实现位置：`packages/fly_stick/src/fly_stick/_core.pyi:78`

<a id="joystickinfo"></a>

### `JoystickInfo`

```python
class JoystickInfo(path: str, name: str)
```

单个操纵杆设备的基本信息。

**属性**

| 名称 | 类型 | 说明 |
| --- | --- | --- |
| <code>path</code> | <code>str</code> | 设备节点路径，如 <code>/dev/input/event0</code>。 |
| <code>name</code> | <code>str</code> | 设备名称；读取失败时为 <code>"Unknown"</code>。 |

<a id="joystickinfo-path"></a>

#### `path`

```python
path: str
```

实现位置：`packages/fly_stick/src/fly_stick/_core.pyi:206`

<a id="joystickinfo-name"></a>

#### `name`

```python
name: str
```

实现位置：`packages/fly_stick/src/fly_stick/_core.pyi:207`

<a id="joystickinfo-__init__"></a>

#### `__init__`

```python
def __init__(path: str, name: str) -> None
```

构造设备信息。

**参数**

| 名称              | 类型             | 默认值         | 说明           |
| ----------------- | ---------------- | -------------- | -------------- |
| <code>path</code> | <code>str</code> | <code>—</code> | 设备节点路径。 |
| <code>name</code> | <code>str</code> | <code>—</code> | 设备名称。     |

实现位置：`packages/fly_stick/src/fly_stick/_core.pyi:209`

实现位置：`packages/fly_stick/src/fly_stick/_core.pyi:198`

<a id="joystickstate"></a>

### `JoystickState`

```python
class JoystickState()
```

一次采样得到的完整操纵杆状态。

包含按硬件 code 索引的轴、按键与帽开关（POV）数值。

**属性**

| 名称 | 类型 | 说明 |
| --- | --- | --- |
| <code>axes</code> | <code>dict[int, float]</code> | 轴 code 到归一化数值（约 -1.0 到 1.0）的映射。 |
| <code>buttons</code> | <code>dict[int, int]</code> | 按键 code 到按下状态（0 未按下，1 按下）的映射。 |
| <code>hats</code> | <code>dict[int, int]</code> | 帽开关 code 到方向值（-1、0 或 1）的映射。 |

**运算符**

| 运算符 | 方法 | 说明 |
| --- | --- | --- |
| <code>==</code> | <code>**eq**</code> | 比较轴、按键与帽开关是否逐一相等。 |
| <code>repr()</code> | <code>**repr**</code> | 返回含轴、按键与帽开关的调试字符串。 |

<a id="joystickstate-axes"></a>

#### `axes`

```python
axes: dict[int, float]
```

实现位置：`packages/fly_stick/src/fly_stick/_core.pyi:229`

<a id="joystickstate-buttons"></a>

#### `buttons`

```python
buttons: dict[int, int]
```

实现位置：`packages/fly_stick/src/fly_stick/_core.pyi:230`

<a id="joystickstate-hats"></a>

#### `hats`

```python
hats: dict[int, int]
```

实现位置：`packages/fly_stick/src/fly_stick/_core.pyi:231`

<a id="joystickstate-__init__"></a>

#### `__init__`

```python
def __init__() -> None
```

构造三个内部映射均为空的初始状态。

实现位置：`packages/fly_stick/src/fly_stick/_core.pyi:233`

<a id="joystickstate-to_dict"></a>

#### `to_dict`

```python
def to_dict() -> dict[str, dict[int, float | int]]
```

转换为按硬件 code 索引的嵌套字典。

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>dict[str, dict[int, float \| int]]</code> | dict[str, dict[int, float \| int]]: 含 <code>"axes"</code>、<code>"buttons"</code> 与 |
| <code>dict[str, dict[int, float \| int]]</code> | <code>"hats"</code> 三个键，其值为 code 到数值的字典。 |

实现位置：`packages/fly_stick/src/fly_stick/_core.pyi:242`

<a id="joystickstate-to_alias_dict"></a>

#### `to_alias_dict`

```python
def to_alias_dict(desc: DeviceDescription) -> dict[str, dict[str, float | int]]
```

转换为按别名索引的嵌套字典。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>desc</code> | <code>DeviceDescription</code> | <code>—</code> | 提供 code 到别名映射的设备描述。 |

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>dict[str, dict[str, float \| int]]</code> | dict[str, dict[str, float \| int]]: 含 <code>"axes"</code>、<code>"buttons"</code> 与 |
| <code>dict[str, dict[str, float \| int]]</code> | <code>"hats"</code> 三个键，其值为别名到数值的字典；没有别名的输入项回退 |
| <code>dict[str, dict[str, float \| int]]</code> | 为 code 的字符串形式。 |

实现位置：`packages/fly_stick/src/fly_stick/_core.pyi:251`

<a id="joystickstate-get_alias_axes"></a>

#### `get_alias_axes`

```python
def get_alias_axes(desc: DeviceDescription) -> dict[str, float]
```

按别名取出各轴数值。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>desc</code> | <code>DeviceDescription</code> | <code>—</code> | 提供轴 code 到别名映射的设备描述。 |

**返回**

| 类型                          | 说明                                   |
| ----------------------------- | -------------------------------------- |
| <code>dict[str, float]</code> | dict[str, float]: 别名到轴数值的字典。 |

实现位置：`packages/fly_stick/src/fly_stick/_core.pyi:266`

<a id="joystickstate-get_alias_buttons"></a>

#### `get_alias_buttons`

```python
def get_alias_buttons(desc: DeviceDescription) -> dict[str, int]
```

按别名取出各按键数值。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>desc</code> | <code>DeviceDescription</code> | <code>—</code> | 提供按键 code 到别名映射的设备描述。 |

**返回**

| 类型                        | 说明                                   |
| --------------------------- | -------------------------------------- |
| <code>dict[str, int]</code> | dict[str, int]: 别名到按键数值的字典。 |

实现位置：`packages/fly_stick/src/fly_stick/_core.pyi:277`

<a id="joystickstate-get_alias_hats"></a>

#### `get_alias_hats`

```python
def get_alias_hats(desc: DeviceDescription) -> dict[str, int]
```

按别名取出各帽开关数值。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>desc</code> | <code>DeviceDescription</code> | <code>—</code> | 提供帽开关 code 到别名映射的设备描述。 |

**返回**

| 类型                        | 说明                                     |
| --------------------------- | ---------------------------------------- |
| <code>dict[str, int]</code> | dict[str, int]: 别名到帽开关数值的字典。 |

实现位置：`packages/fly_stick/src/fly_stick/_core.pyi:288`

实现位置：`packages/fly_stick/src/fly_stick/_core.pyi:218`

<a id="pydevicepool"></a>

### `PyDevicePool`

```python
class PyDevicePool(device_descs: dict[str, DeviceDescription], debounce_seconds: float = 0.1, btn_mode: DeviceButtonMode = ...)
```

多个操纵杆设备的异步状态池。

按逻辑名称管理一组 `DeviceDescription`，异步初始化设备、合并各设备的输入状态并执行按键去抖；状态通过 `fetch` 系列方法获取。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>device_descs</code> | <code>dict[str, DeviceDescription]</code> | <code>—</code> | 逻辑设备名到设备描述的映射。 |
| <code>debounce_seconds</code> | <code>float</code> | <code>0.1</code> | 按键去抖间隔，单位秒；默认为 0.1。 |
| <code>btn_mode</code> | <code>DeviceButtonMode</code> | <code>...</code> | 按键触发模式，默认为 <code>hold</code>。 |

```python
import asyncio

from fly_stick import DeviceDescription, PyDevicePool

async def main() -> None:
    pool = PyDevicePool(
        {
            "ta320": DeviceDescription.from_toml(
                "devices/Thrustmaster/ta320.toml"
            ),
        }
    )
    await pool.reset()
    states = await pool.fetch(timeout_seconds=1.0)
    print(states["ta320"].axes)
    await pool.stop()

asyncio.run(main())
```

> [!NOTE]
>
> 设备池不再使用时应调用 `await pool.stop()`，以释放设备与后台任务。

<a id="pydevicepool-__init__"></a>

#### `__init__`

```python
def __init__(device_descs: dict[str, DeviceDescription], debounce_seconds: float = 0.1, btn_mode: DeviceButtonMode = ...) -> None
```

记录设备描述、去抖时长与按键语义模式，设备在 `reset()` 中打开。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>device_descs</code> | <code>dict[str, DeviceDescription]</code> | <code>—</code> | 逻辑设备名到设备描述的映射。 |
| <code>debounce_seconds</code> | <code>float</code> | <code>0.1</code> | 按键与帽开关的去抖时长，单位秒。 |
| <code>btn_mode</code> | <code>DeviceButtonMode</code> | <code>...</code> | 按键语义模式，决定读取后是否清空按键与帽。 |

实现位置：`packages/fly_stick/src/fly_stick/_core.pyi:551`

<a id="pydevicepool-reset"></a>

#### `reset`

```python
def reset() -> dict[str, tuple[DeviceDescription, JoystickInfo]]
```

按注册的设备描述初始化设备池并启动事件循环。

必须在调用 `fetch` 系列方法之前等待本方法完成。

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>dict[str, tuple[DeviceDescription, JoystickInfo]]</code> | dict[str, tuple[DeviceDescription, JoystickInfo]]: 逻辑设备名到 |
| <code>dict[str, tuple[DeviceDescription, JoystickInfo]]</code> | <code>(设备描述, 设备信息)</code> 的映射。 |

实现位置：`packages/fly_stick/src/fly_stick/_core.pyi:565`

<a id="pydevicepool-fetch_nowait"></a>

#### `fetch_nowait`

```python
def fetch_nowait() -> dict[str, JoystickState]
```

非阻塞地返回各设备最近一次的状态。

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>dict[str, JoystickState]</code> | dict[str, JoystickState]: 逻辑设备名到当前状态的映射。 |

**异常**

| 类型                      | 说明                             |
| ------------------------- | -------------------------------- |
| <code>RuntimeError</code> | 设备池尚未初始化或已停止时抛出。 |

```python
states = pool.fetch_nowait()
for name, state in states.items():
    print(name, state.axes)
```

实现位置：`packages/fly_stick/src/fly_stick/_core.pyi:576`

<a id="pydevicepool-fetch"></a>

#### `fetch`

```python
def fetch(timeout_seconds: float | None = None) -> dict[str, JoystickState]
```

等待状态变化或超时，然后返回各设备状态。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>timeout_seconds</code> | <code>float \| None</code> | <code>None</code> | 超时秒数；<code>None</code> 表示一直等待。 |

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>dict[str, JoystickState]</code> | dict[str, JoystickState]: 逻辑设备名到当前状态的映射。 |

**异常**

| 类型                      | 说明                                     |
| ------------------------- | ---------------------------------------- |
| <code>RuntimeError</code> | 设备池未初始化、已停止或等待超时时抛出。 |

实现位置：`packages/fly_stick/src/fly_stick/_core.pyi:594`

<a id="pydevicepool-stop"></a>

#### `stop`

```python
def stop() -> None
```

停止设备池并释放设备与后台任务。

> [!NOTE]
>
> 设备池不再使用时务必调用本方法以完成清理。

实现位置：`packages/fly_stick/src/fly_stick/_core.pyi:609`

<a id="pydevicepool-debounce_time"></a>

#### `debounce_time`

```python
debounce_time: float
```

当前按键去抖间隔，单位秒。

实现位置：`packages/fly_stick/src/fly_stick/_core.pyi:618`

<a id="pydevicepool-devices"></a>

#### `devices`

```python
devices: dict[str, tuple[DeviceDescription, JoystickInfo]]
```

已注册的逻辑设备名到 `(设备描述, 设备信息)` 的映射。

实现位置：`packages/fly_stick/src/fly_stick/_core.pyi:622`

<a id="pydevicepool-button_mode"></a>

#### `button_mode`

```python
button_mode: DeviceButtonMode
```

当前按键触发模式。

实现位置：`packages/fly_stick/src/fly_stick/_core.pyi:626`

实现位置：`packages/fly_stick/src/fly_stick/_core.pyi:514`

<a id="pyjoystick"></a>

### `PyJoystick`

```python
class PyJoystick(device_path: str)
```

单个操纵杆设备的高层封装。

打开指定 evdev 设备并记录其轴、按键与帽开关能力，提供阻塞式状态读取；设备生命周期由该对象持有。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>device_path</code> | <code>str</code> | <code>—</code> | 设备节点路径，如 <code>/dev/input/event0</code>。 |

```python
from fly_stick import PyJoystick

joystick = PyJoystick("/dev/input/js0")
state = joystick.get_state()
print(state.axes, state.buttons, state.hats)
```

<a id="pyjoystick-__init__"></a>

#### `__init__`

```python
def __init__(device_path: str) -> None
```

打开设备节点并缓存其轴、按键与帽开关能力。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>device_path</code> | <code>str</code> | <code>—</code> | 设备节点路径，如 <code>/dev/input/event0</code>。 |

实现位置：`packages/fly_stick/src/fly_stick/_core.pyi:496`

<a id="pyjoystick-get_state"></a>

#### `get_state`

```python
def get_state() -> JoystickState
```

读取一次当前状态。

**返回**

| 类型                       | 说明                             |
| -------------------------- | -------------------------------- |
| <code>JoystickState</code> | 本次采样的轴、按键与帽开关数值。 |

**异常**

| 类型                 | 说明                 |
| -------------------- | -------------------- |
| <code>OSError</code> | 读取设备失败时抛出。 |

实现位置：`packages/fly_stick/src/fly_stick/_core.pyi:503`

实现位置：`packages/fly_stick/src/fly_stick/_core.pyi:477`

<a id="sidestickaxistelemetry"></a>

### `SidestickAxisTelemetry`

```python
class SidestickAxisTelemetry
```

单根侧杆单个轴的力反馈遥测。

**属性**

| 名称 | 类型 | 说明 |
| --- | --- | --- |
| <code>position_rad</code> | <code>float</code> | 轴的角位置，单位弧度。 |
| <code>velocity_rad_s</code> | <code>float</code> | 轴的角速度，单位弧度每秒。 |
| <code>current_a</code> | <code>float</code> | 轴的电机电流，单位安培。 |

<a id="sidestickaxistelemetry-position_rad"></a>

#### `position_rad`

```python
position_rad: float
```

实现位置：`packages/fly_stick/src/fly_stick/_core.pyi:63`

<a id="sidestickaxistelemetry-velocity_rad_s"></a>

#### `velocity_rad_s`

```python
velocity_rad_s: float
```

实现位置：`packages/fly_stick/src/fly_stick/_core.pyi:64`

<a id="sidestickaxistelemetry-current_a"></a>

#### `current_a`

```python
current_a: float
```

实现位置：`packages/fly_stick/src/fly_stick/_core.pyi:65`

实现位置：`packages/fly_stick/src/fly_stick/_core.pyi:54`

<a id="sidesticksticktelemetry"></a>

### `SidestickStickTelemetry`

```python
class SidestickStickTelemetry
```

单根侧杆的俯仰与滚转遥测。

**属性**

| 名称               | 类型                                | 说明         |
| ------------------ | ----------------------------------- | ------------ |
| <code>roll</code>  | <code>SidestickAxisTelemetry</code> | 滚转轴遥测。 |
| <code>pitch</code> | <code>SidestickAxisTelemetry</code> | 俯仰轴遥测。 |

<a id="sidesticksticktelemetry-roll"></a>

#### `roll`

```python
roll: SidestickAxisTelemetry
```

实现位置：`packages/fly_stick/src/fly_stick/_core.pyi:75`

<a id="sidesticksticktelemetry-pitch"></a>

#### `pitch`

```python
pitch: SidestickAxisTelemetry
```

实现位置：`packages/fly_stick/src/fly_stick/_core.pyi:76`

实现位置：`packages/fly_stick/src/fly_stick/_core.pyi:67`

<a id="fetch_connected_joysticks"></a>

### `fetch_connected_joysticks`

```python
def fetch_connected_joysticks() -> list[JoystickInfo]
```

枚举当前连接的输入设备。

通过 evdev 枚举系统输入设备并保留设备路径与名称；名称读取失败时回退为 `"Unknown"`。

**返回**

| 类型                            | 说明                                       |
| ------------------------------- | ------------------------------------------ |
| <code>list[JoystickInfo]</code> | list[JoystickInfo]: 已连接设备的信息列表。 |

```python
from fly_stick import fetch_connected_joysticks

for device in fetch_connected_joysticks():
    print(device.path, device.name)
```

实现位置：`packages/fly_stick/src/fly_stick/_core.pyi:299`
