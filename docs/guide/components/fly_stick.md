# fly_stick：接入真实飞行手柄

`fly_stick` 是 Linux 下的操纵杆输入库，发行名为 `fly-stick`，导入名为 `fly_stick`。Rust 与 PyO3 负责打开 evdev 设备、维护事件状态机；Python 侧提供设备对象、TOML 设备描述与主动侧杆的 UDP 遥测接口。把真实手柄接进 FlyRuler 仿真时，输入读取、按键去抖与轴映射都由这个包承担。

使用前提：

- 输入后端只在 Linux 上编译。`fly_stick._core` 在 `packages/fly_stick/src/lib.rs` 中以 `#[cfg(target_os = "linux")]` 条件编译，其他平台上导入 `fly_stick` 会失败。
- 设备节点位于 `/dev/input/event*`，当前用户需要有读取权限（常见做法是加入 `input` 组，或为设备配置 udev 规则）。
- 主动侧杆走 UDP 与 Teensy 通信，需要本机能访问 `teensy_host`，并占用 `logic_port` 与 `state_port`。

> [!NOTE]
>
> 设备访问与设备生命周期由 Rust 管理，Python 侧不轮询底层事件状态机。

## 用途

| 你想要的能力 | 入口 |
| --- | --- |
| 列出系统里能读到的输入设备 | `fly_stick.fetch_connected_joysticks()` |
| 读取某个设备节点的轴、按键与帽 | `fly_stick.PyJoystick` 与 `PyJoystick.get_state()` |
| 用 TOML 描述给设备起逻辑名 | `fly_stick.DeviceDescription.from_toml()` |
| 同时管理多个设备并按逻辑名取状态 | `fly_stick.PyDevicePool` |
| 选择按键的触发或保持语义 | `fly_stick.DeviceButtonMode.trigger()` 与 `DeviceButtonMode.hold()` |
| 按别名而不是裸数值码读取 | `JoystickState.get_alias_axes()` 与同类方法 |
| 接入主动侧杆遥测并回发飞机状态 | `fly_stick.ActiveSidestick` 与 `ActiveSidestickConfig` |

这个包不包含飞行器模型、控制器或可视化；它把物理手柄的状态读成归一化数值，并在 UDP 上收发主动侧杆状态与飞机状态。

## 安装

发行名 `fly-stick`，wheel 由 maturin 构建，只发布 Linux 平台产物：

```bash
pip install fly-stick
```

在源码仓库里工作时，用子模块的 justfile 同步依赖并把扩展模块装进当前虚拟环境：

```bash
cd packages/fly_stick
just setup
```

`just setup` 执行 `uv sync --group dev` 与 `uv run maturin develop`。模型侧示例通过 editable 依赖使用这个包，例如 `cd models/fr_gtm && just setup-stick`。

导入名与发行名不同：

```python
import fly_stick

print(fly_stick.__all__)
```

## 使用范式

### 写一份设备描述

设备描述是 TOML 文件，顶层记录设备名与元信息，`[[axes]]`、`[[buttons]]`、`[[hats]]` 各自列出条目；每项必须给 `code`，`alias` 可省略。

```toml
device_name = "Thrustmaster T.16000M"
author = "WindLX"
created = "2025-06-16"
description = "Thrustmaster T.16000M Device Description File"

[[axes]]
code = 0
alias = "ABS_X"

[[axes]]
code = 1
alias = "ABS_Y"

[[buttons]]
code = 288
alias = "BTN_TRIGGER"

[[hats]]
code = 16
alias = "ABS_HAT0X"
```

`device_name` 要与 `fetch_connected_joysticks()` 返回的 `JoystickInfo.name` 精确一致，设备池据此匹配物理设备；省略 `device_name` 时取默认值 `Unknown Device`。`code` 是 evdev 数值码，`alias` 省略时别名映射以数值码的字符串形式作键。仓库自带 `packages/fly_stick/devices/` 下的描述文件，覆盖 Thrustmaster T.16000M、TCA Q-Eng、TWCS、T.A320 与 Microsoft X-Box 360 手柄。

### 用设备池读轴与按键

```python
import asyncio

from fly_stick import DeviceDescription, PyDevicePool


async def main() -> None:
    desc = DeviceDescription.from_toml(
        "packages/fly_stick/devices/Thrustmaster/t16000m.toml"
    )
    pool = PyDevicePool(device_descs={"stick": desc}, debounce_seconds=0.1)
    devices = await pool.reset()
    if "stick" not in devices:
        raise RuntimeError("没有匹配到 Thrustmaster T.16000M")

    state = pool.fetch_nowait()["stick"]
    axes = state.get_alias_axes(desc)
    buttons = state.get_alias_buttons(desc)
    print(axes.get("ABS_X"), axes.get("ABS_Y"), buttons.get("BTN_TRIGGER", 0))

    await pool.stop()


asyncio.run(main())
```

`reset()` 启动后台监控并返回逻辑名到设备信息的映射；设备在构造时匹配，匹配失败只在日志里给出 warning，不会抛错。`fetch_nowait()` 在未调用 `reset()` 时抛 `RuntimeError`；`await pool.fetch(timeout_seconds=1.0)` 会等到状态变化或超时。轴的值域是 `[-1, 1]`，按键是 0 或 1，帽是 -1、0 或 1。轴不做去抖，按键与帽受 `debounce_seconds` 限制，默认为 0.1 秒。

### 选按键语义

```python
from fly_stick import DeviceButtonMode

pool = PyDevicePool(device_descs={"stick": desc}, btn_mode=DeviceButtonMode.trigger())
pool.button_mode = DeviceButtonMode.hold()
```

Trigger 模式在每次读取后把按键与帽清零，适合一次按下只触发一次的动作；Hold 模式保持按下状态直到松开。构造参数的默认值是 Hold。

### 读取单个设备节点

```python
from fly_stick import PyJoystick, fetch_connected_joysticks

for info in fetch_connected_joysticks():
    print(info.path, info.name)

joystick = PyJoystick("/dev/input/event3")
print(joystick.get_state().to_dict())
```

`fetch_connected_joysticks()` 通过 evdev 枚举设备，取不到名字时 `name` 为 `Unknown`；`PyJoystick.get_state()` 用非阻塞读，没有新事件时返回空状态，打开或读取失败抛 `IOError`。

### 接入主动侧杆

```python
import asyncio

from fly_stick import ActiveSidestick, ActiveSidestickConfig


async def main() -> None:
    sidestick = ActiveSidestick(
        ActiveSidestickConfig(teensy_host="30.30.30.6", stale_after_ms=100)
    )
    await sidestick.start()
    state = await sidestick.fetch(timeout_seconds=1.0)
    if state.connected and not state.stale:
        print(state.stick_1.roll.position_rad, state.ap_enabled, state.active)
    sidestick.send_aircraft_state(0.0, 0.0, 0.0)
    await sidestick.stop()


asyncio.run(main())
```

`ActiveSidestickConfig` 的字段与默认值：`bind_host` 为 `0.0.0.0`，`teensy_host` 为 `30.30.30.6`，`command_port` 为 5405，`logic_port` 为 5406，`state_port` 为 5407，`stale_after_ms` 为 100。`state.stick_1` 与 `state.stick_2` 各含 `roll` 与 `pitch`，每个轴给出 `position_rad`、`velocity_rad_s` 与 `current_a`；`ap_enabled`、`active`、`coupling_disconnected` 来自逻辑包；`connected` 表示收到过状态包且未陈旧。`send_aircraft_state(aoa_rad, elevator_rad, aileron_rad)` 把迎角、升降舵与副翼状态发给 Teensy；接收端只接受来自 `teensy_host` 且源端口等于 `command_port` 的包。

### 把轴映射成模型输入

`models/fr_gtm/examples/fly_stick_gtm.py` 给出了一条完整路径：按别名取出 `ABS_X`、`ABS_Y`、`ABS_RZ`、`ABS_THROTTLE` 与 `BTN_TRIGGER`，先扣死区再乘舵面行程与 `control_scale`，油门轴从 `[-1, 1]` 线性映射到 `[0, 100]` 百分比，最后按 `cfg.actuator.position_lower` 与 `position_upper` 限幅。

```python
import math


def deadband(value: float, threshold: float) -> float:
    magnitude = abs(value)
    if magnitude <= threshold:
        return 0.0
    return math.copysign((magnitude - threshold) / (1.0 - threshold), value)


def to_command(
    axes: dict[str, float],
    elevator_limit: float,
    aileron_limit: float,
    rudder_limit: float,
    control_scale: float = 0.6,
) -> tuple[float, float, float]:
    pitch = deadband(-axes.get("ABS_Y", 0.0), 0.03)
    roll = deadband(-axes.get("ABS_X", 0.0), 0.03)
    yaw = deadband(-axes.get("ABS_RZ", 0.0), 0.03)
    return (
        pitch * elevator_limit * control_scale,
        roll * aileron_limit * control_scale,
        yaw * rudder_limit * control_scale,
    )
```

`models/fr_gtm/examples/fly_active_sidestick_gtm.py` 在这个基础上把 T16000 的方向舵与油门和主动侧杆的滚转、俯仰合并，合并逻辑在 `models/fr_gtm/src/fr_gtm/stick_input.py` 的 `merge_active_sidestick_axes()`。

## 示例

- `packages/fly_stick/examples/single_device.py` 与 `multi_device.py`：按设备路径异步监控状态变化。
- `packages/fly_stick/examples/device_pool.py`、`device_pool_block.py`、`alias.py`、`btn_mode.py`：设备池的默认读取、阻塞读取、别名读取与按键模式用法。
- `packages/fly_stick/examples/active_sidestick.py`：读取主动侧杆遥测并回发控制面状态。
- `models/fr_gtm/examples/fly_stick_gtm.py`：用 T16000 闭环驾驶 GTM；在 `models/fr_gtm` 下先执行 `just setup-stick`，再用 `just example-fly-stick` 运行。
- `models/fr_gtm/examples/fly_active_sidestick_gtm.py`：主动侧杆与 T16000 联合输入；用 `just example-active-sidestick` 运行。
- `models/fr_f16/examples/fly_stick_f16.py`：闭环驾驶 F-16；在 `models/fr_f16` 下用 `just example-fly-stick` 运行。
- 无硬件冒烟：`cd models/fr_gtm && just test-examples-stick`。

## 排障

| 现象 | 先查什么 |
| --- | --- |
| 导入 `fly_stick` 报缺少 `_core` | 平台是否为 Linux；`_core` 只在 Linux 目标下编译 |
| 打开设备抛 `IOError` | `/dev/input/event*` 的读权限；用 `fetch_connected_joysticks()` 确认节点存在 |
| 设备池里没有对应的逻辑名 | TOML 的 `device_name` 与枚举出的 `name` 是否精确一致；匹配失败只记 warning |
| 按键连续触发或抖动 | `debounce_seconds` 的取值；Trigger 与 Hold 语义是否选对 |
| `fetch_nowait()` 抛 `RuntimeError` | 是否先 `await pool.reset()` 启动了监控 |
| `fetch()` 抛 `RuntimeError` 并提示超时 | 超时窗口内没有状态变化；放宽 `timeout_seconds` |
| 主动侧杆 `connected` 为 `False` | `teensy_host` 与 `command_port` 是否与 Teensy 一致；源 IP 与源端口是否匹配；`stale_after_ms` 是否过小 |
| `send_aircraft_state()` 抛 `RuntimeError` | 是否已 `await start()`；`ValueError` 表示 IQ24 取值非有限或越界 |

## 相关页面

- [fly_stick 实现](../../dev/components/fly_stick.md)：Rust 设备层、公开接口与扩展点
- [API 参考](../../api/fly_stick/index.md)：公开签名与成员列表
- [用户手册](../index.md)：安装与任务入口
- [术语表](../glossary.md)：术语在仓库中的统一用法
