# fly_stick

> 本页由 `fr-docs-dev gen-api` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

FlyStick：Linux evdev 操纵杆的 Python 接口。

对 Rust/PyO3 扩展 `fly_stick._core` 的公开类型与函数做统一导出，包括设备枚举与状态读取、TOML 设备描述与多设备状态池。

## 公开成员

| 名称                                                      | 类型 | 定义位置 |
| --------------------------------------------------------- | ---- | -------- |
| [`DeviceButtonMode`](#devicebuttonmode)                   | 类   | 本页     |
| [`DeviceDescription`](#devicedescription)                 | 类   | 本页     |
| [`DeviceItem`](#deviceitem)                               | 类   | 本页     |
| [`JoystickInfo`](#joystickinfo)                           | 类   | 本页     |
| [`JoystickState`](#joystickstate)                         | 类   | 本页     |
| [`PyDevicePool`](#pydevicepool)                           | 类   | 本页     |
| [`PyJoystick`](#pyjoystick)                               | 类   | 本页     |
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
| <code>str()</code> | <code>&#95;&#95;str&#95;&#95;</code> | 返回 <code>"Trigger"</code> 或 <code>"Hold"</code>。 |
| <code>repr()</code> | <code>&#95;&#95;repr&#95;&#95;</code> | 返回 <code>DeviceButtonMode.Trigger</code> 形式的调试字符串。 |
| <code>==</code> | <code>&#95;&#95;eq&#95;&#95;</code> | 比较两个按键模式是否相同。 |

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

实现位置：`packages/fly_stick/src/fly_stick/_core.pyi:149`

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

实现位置：`packages/fly_stick/src/fly_stick/_core.pyi:160`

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

实现位置：`packages/fly_stick/src/fly_stick/_core.pyi:168`

实现位置：`packages/fly_stick/src/fly_stick/_core.pyi:129`

<a id="devicedescription"></a>

### `DeviceDescription`

```python
class DeviceDescription(device_name: str | None = None, author: str | None = None, created: str | None = None, description: str | None = None, axes: list[DeviceItem] | None = None, buttons: list[DeviceItem] | None = None, hats: list[DeviceItem] | None = None, device_path: str | None = None)
```

完整描述一个操纵杆或手柄设备的输入布局。

保存设备元数据（名称、可选设备路径、作者、创建日期、说明）以及全部输入元素（轴、按键、帽开关）。既可从 TOML 文件加载，也可据此构造初始 `JoystickState`。

**属性**

| 名称 | 类型 | 说明 |
| --- | --- | --- |
| <code>device_name</code> | <code>str</code> | 设备名称；未提供时默认为 <code>"Unknown Device"</code>。 |
| <code>device_path</code> | <code>str \| None</code> | 可选的 evdev 设备路径；同名设备不唯一时用它消歧。 |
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

实现位置：`packages/fly_stick/src/fly_stick/_core.pyi:233`

<a id="devicedescription-device_path"></a>

#### `device_path`

```python
device_path: str | None
```

实现位置：`packages/fly_stick/src/fly_stick/_core.pyi:234`

<a id="devicedescription-author"></a>

#### `author`

```python
author: str | None
```

实现位置：`packages/fly_stick/src/fly_stick/_core.pyi:235`

<a id="devicedescription-created"></a>

#### `created`

```python
created: str | None
```

实现位置：`packages/fly_stick/src/fly_stick/_core.pyi:236`

<a id="devicedescription-description"></a>

#### `description`

```python
description: str | None
```

实现位置：`packages/fly_stick/src/fly_stick/_core.pyi:237`

<a id="devicedescription-axes"></a>

#### `axes`

```python
axes: list[DeviceItem]
```

实现位置：`packages/fly_stick/src/fly_stick/_core.pyi:238`

<a id="devicedescription-buttons"></a>

#### `buttons`

```python
buttons: list[DeviceItem]
```

实现位置：`packages/fly_stick/src/fly_stick/_core.pyi:239`

<a id="devicedescription-hats"></a>

#### `hats`

```python
hats: list[DeviceItem]
```

实现位置：`packages/fly_stick/src/fly_stick/_core.pyi:240`

<a id="devicedescription-__init__"></a>

#### `__init__`

```python
def __init__(device_name: str | None = None, author: str | None = None, created: str | None = None, description: str | None = None, axes: list[DeviceItem] | None = None, buttons: list[DeviceItem] | None = None, hats: list[DeviceItem] | None = None, device_path: str | None = None) -> None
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
| <code>device_path</code> | <code>str \| None</code> | <code>None</code> | 设备节点路径；为 <code>None</code> 时按唯一名称匹配。 |

实现位置：`packages/fly_stick/src/fly_stick/_core.pyi:242`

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

实现位置：`packages/fly_stick/src/fly_stick/_core.pyi:266`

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

实现位置：`packages/fly_stick/src/fly_stick/_core.pyi:282`

实现位置：`packages/fly_stick/src/fly_stick/_core.pyi:206`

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

实现位置：`packages/fly_stick/src/fly_stick/_core.pyi:194`

<a id="deviceitem-alias"></a>

#### `alias`

```python
alias: str | None
```

实现位置：`packages/fly_stick/src/fly_stick/_core.pyi:195`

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

实现位置：`packages/fly_stick/src/fly_stick/_core.pyi:197`

实现位置：`packages/fly_stick/src/fly_stick/_core.pyi:186`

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

实现位置：`packages/fly_stick/src/fly_stick/_core.pyi:17`

<a id="joystickinfo-name"></a>

#### `name`

```python
name: str
```

实现位置：`packages/fly_stick/src/fly_stick/_core.pyi:18`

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

实现位置：`packages/fly_stick/src/fly_stick/_core.pyi:20`

实现位置：`packages/fly_stick/src/fly_stick/_core.pyi:9`

<a id="joystickstate"></a>

### `JoystickState`

```python
class JoystickState()
```

轴、按键与方向帽状态；完整快照或本轮事件差分由读取方法决定。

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
| <code>==</code> | <code>&#95;&#95;eq&#95;&#95;</code> | 比较轴、按键与帽开关是否逐一相等。 |
| <code>repr()</code> | <code>&#95;&#95;repr&#95;&#95;</code> | 返回含轴、按键与帽开关的调试字符串。 |

<a id="joystickstate-axes"></a>

#### `axes`

```python
axes: dict[int, float]
```

实现位置：`packages/fly_stick/src/fly_stick/_core.pyi:40`

<a id="joystickstate-buttons"></a>

#### `buttons`

```python
buttons: dict[int, int]
```

实现位置：`packages/fly_stick/src/fly_stick/_core.pyi:41`

<a id="joystickstate-hats"></a>

#### `hats`

```python
hats: dict[int, int]
```

实现位置：`packages/fly_stick/src/fly_stick/_core.pyi:42`

<a id="joystickstate-__init__"></a>

#### `__init__`

```python
def __init__() -> None
```

构造三个内部映射均为空的初始状态。

实现位置：`packages/fly_stick/src/fly_stick/_core.pyi:44`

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

实现位置：`packages/fly_stick/src/fly_stick/_core.pyi:53`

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

实现位置：`packages/fly_stick/src/fly_stick/_core.pyi:62`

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

实现位置：`packages/fly_stick/src/fly_stick/_core.pyi:77`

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

实现位置：`packages/fly_stick/src/fly_stick/_core.pyi:88`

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

实现位置：`packages/fly_stick/src/fly_stick/_core.pyi:99`

实现位置：`packages/fly_stick/src/fly_stick/_core.pyi:29`

<a id="pydevicepool"></a>

### `PyDevicePool`

```python
class PyDevicePool(device_descs: dict[str, DeviceDescription], debounce_seconds: float = 0.1, button_mode: DeviceButtonMode = ...)
```

多个操纵杆设备的异步状态池。

按逻辑名称管理一组 `DeviceDescription`，异步初始化设备、合并各设备的输入事件为完整快照并执行按键按下去抖；状态通过 `fetch` 系列方法获取。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>device_descs</code> | <code>dict[str, DeviceDescription]</code> | <code>—</code> | 逻辑设备名到设备描述的映射。 |
| <code>debounce_seconds</code> | <code>float</code> | <code>0.1</code> | 按键去抖间隔，单位秒；默认为 0.1。 |
| <code>button_mode</code> | <code>DeviceButtonMode</code> | <code>...</code> | 按键触发模式，默认为 <code>Hold</code>。 |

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
def __init__(device_descs: dict[str, DeviceDescription], debounce_seconds: float = 0.1, button_mode: DeviceButtonMode = ...) -> None
```

记录设备描述、去抖时长与按键语义模式，设备在 `reset()` 中打开。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>device_descs</code> | <code>dict[str, DeviceDescription]</code> | <code>—</code> | 逻辑设备名到设备描述的映射。 |
| <code>debounce_seconds</code> | <code>float</code> | <code>0.1</code> | 按钮按下边沿的去抖时长，单位秒；释放、轴与方向帽 不受去抖影响。 |
| <code>button_mode</code> | <code>DeviceButtonMode</code> | <code>...</code> | 按键语义模式。 |

实现位置：`packages/fly_stick/src/fly_stick/_core.pyi:366`

<a id="pydevicepool-reset"></a>

#### `reset`

```python
def reset() -> Future[dict[str, tuple[DeviceDescription, JoystickInfo]]]
```

重新枚举、匹配并预打开全部设备，成功后启动监控。

必须在调用 `fetch` 系列方法之前等待本方法完成。

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>Future[dict[str, tuple[DeviceDescription, JoystickInfo]]]</code> | 可等待的 Future；完成结果为逻辑设备名到 <code>(设备描述, 设备信息)</code> 的映射。 |

**异常**

| 类型                     | 说明                                   |
| ------------------------ | -------------------------------------- |
| <code>LookupError</code> | 某个描述没有匹配设备。                 |
| <code>ValueError</code>  | 名称匹配不唯一或配置重复。             |
| <code>OSError</code>     | 任一设备打开失败；此时整个池保持停止。 |

实现位置：`packages/fly_stick/src/fly_stick/_core.pyi:381`

<a id="pydevicepool-fetch_nowait"></a>

#### `fetch_nowait`

```python
def fetch_nowait() -> dict[str, JoystickState]
```

非阻塞地返回各设备当前完整快照。

本方法有独立读取进度；调用它不会消费 `fetch()` 等待的变化。

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>dict[str, JoystickState]</code> | 可等待的 Future；完成结果为逻辑设备名到当前完整快照的映射。 |

**异常**

| 类型                      | 说明                                           |
| ------------------------- | ---------------------------------------------- |
| <code>RuntimeError</code> | 设备池尚未初始化或已停止时抛出。               |
| <code>OSError</code>      | 监视设备发生读取故障时抛出，故障会停止整个池。 |

```python
states = pool.fetch_nowait()
for name, state in states.items():
    print(name, state.axes)
```

实现位置：`packages/fly_stick/src/fly_stick/_core.pyi:396`

<a id="pydevicepool-fetch"></a>

#### `fetch`

```python
def fetch(timeout_seconds: float | None = None) -> Future[dict[str, JoystickState]]
```

等待状态变化或超时，然后返回各设备当前完整快照。

同一设备池同时只允许一个 `fetch()` 等待；取消等待会释放该限制。 `Trigger` 模式下每次按下会对每种读取入口锁存为一次脉冲；多次按下在两次观察之间合并为一个脉冲。`fetch()` 与 `fetch_nowait()` 的进度独立。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>timeout_seconds</code> | <code>float \| None</code> | <code>None</code> | 超时秒数；<code>None</code> 表示一直等待。 |

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>Future[dict[str, JoystickState]]</code> | 可等待的 Future；完成结果为逻辑设备名到当前完整快照的映射。 |

**异常**

| 类型 | 说明 |
| --- | --- |
| <code>RuntimeError</code> | 设备池未运行，或已有另一 <code>fetch()</code> 等待。 |
| <code>TimeoutError</code> | 超时。 |
| <code>OSError</code> | 监控时设备读失败；整个池停止，需显式调用 <code>reset()</code> 恢复。 |

实现位置：`packages/fly_stick/src/fly_stick/_core.pyi:417`

<a id="pydevicepool-stop"></a>

#### `stop`

```python
def stop() -> Future[None]
```

停止设备池并释放设备与后台任务。

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>Future[None]</code> | 可等待的 Future；全部监控任务退出并释放设备后以 <code>None</code> 完成。 |

> [!NOTE]
>
> 设备池不再使用时务必等待本方法完成清理。

实现位置：`packages/fly_stick/src/fly_stick/_core.pyi:438`

<a id="pydevicepool-debounce_time"></a>

#### `debounce_time`

```python
debounce_time: float
```

当前按键去抖间隔，单位秒。

实现位置：`packages/fly_stick/src/fly_stick/_core.pyi:450`

<a id="pydevicepool-devices"></a>

#### `devices`

```python
devices: dict[str, tuple[DeviceDescription, JoystickInfo]]
```

已注册的逻辑设备名到 `(设备描述, 设备信息)` 的映射。

实现位置：`packages/fly_stick/src/fly_stick/_core.pyi:454`

<a id="pydevicepool-button_mode"></a>

#### `button_mode`

```python
button_mode: DeviceButtonMode
```

当前按键触发模式。

实现位置：`packages/fly_stick/src/fly_stick/_core.pyi:458`

实现位置：`packages/fly_stick/src/fly_stick/_core.pyi:329`

<a id="pyjoystick"></a>

### `PyJoystick`

```python
class PyJoystick(device_path: str)
```

单个操纵杆设备的高层封装。

打开指定 evdev 设备并记录其轴、按键与帽开关能力，提供非阻塞的事件差分读取；设备生命周期由该对象持有。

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

实现位置：`packages/fly_stick/src/fly_stick/_core.pyi:311`

<a id="pyjoystick-get_state"></a>

#### `get_state`

```python
def get_state() -> JoystickState
```

非阻塞地读取本批事件差分。

**返回**

| 类型                       | 说明                             |
| -------------------------- | -------------------------------- |
| <code>JoystickState</code> | 本次采样的轴、按键与帽开关数值。 |

**异常**

| 类型                 | 说明                 |
| -------------------- | -------------------- |
| <code>OSError</code> | 读取设备失败时抛出。 |

实现位置：`packages/fly_stick/src/fly_stick/_core.pyi:318`

实现位置：`packages/fly_stick/src/fly_stick/_core.pyi:292`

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

实现位置：`packages/fly_stick/src/fly_stick/_core.pyi:110`
