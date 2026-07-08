# Stick 工具

`fly_stick` 是 FlyRuler 工具链中的实时输入工具，用于在 Linux 上读取游戏控制器、飞行摇杆、油门杆和脚舵等 `evdev` 输入设备。它不参与模型编译，而是面向人机输入、硬件在环和飞行模拟控制台等场景。

## 适用场景

- 使用真实摇杆驱动 FlyRuler 生成模型或外部仿真器。
- 同时读取多个输入设备，例如摇杆、油门和脚舵。
- 按设备描述文件把底层 axis / button / hat code 转成稳定别名。
- 在实时循环中使用非阻塞读取，或在 asyncio 程序中等待输入事件。

`fly_stick` 当前只支持 Linux。它通过系统 `evdev` 接口读取 `/dev/input/event*` 设备；Windows 和 macOS 需要单独的平台后端。

## 安装

```bash
uv add fly-stick
```

源码开发：

```bash
cd toolkit/fly_stick
uv sync
uv run maturin develop
```

如果当前用户没有权限读取 `/dev/input/event*`，需要按系统策略把用户加入 `input` 组，或配置 udev 规则。

## 单设备读取

```python
import fly_stick

devices = fly_stick.fetch_connected_joysticks()
if not devices:
    raise RuntimeError("no joystick found")

joystick = fly_stick.PyJoystick(devices[0].path)
state = joystick.get_state()

print(state.axes)
print(state.buttons)
print(state.hats)
```

`JoystickState` 使用底层事件 code 作为键。若需要稳定的工程命名，建议使用设备描述文件和 alias。

## 设备池

多设备场景使用 `PyDevicePool`。设备池按逻辑名称管理设备，并支持 `fetch()` 和 `fetch_nowait()` 两种读取方式。

```python
import asyncio
from fly_stick import DeviceButtonMode, DeviceDescription, PyDevicePool


async def main():
    pool = PyDevicePool(
        device_descs={
            "stick": DeviceDescription.from_toml("devices/Thrustmaster/t16000m.toml"),
            "throttle": DeviceDescription.from_toml("devices/Thrustmaster/twcs.toml"),
        },
        debounce_seconds=0.1,
        btn_mode=DeviceButtonMode.hold(),
    )

    await pool.reset()

    try:
        while True:
            states = pool.fetch_nowait()
            stick = states["stick"].to_alias_dict(pool.devices["stick"][0])
            print(stick)
            await asyncio.sleep(0.01)
    finally:
        await pool.stop()


asyncio.run(main())
```

使用 `fetch()` 或 `fetch_nowait()` 前必须先调用 `await pool.reset()`。

## 按钮模式

`DeviceButtonMode` 控制按钮语义：

| 模式 | 行为 | 适合场景 |
| ---- | ---- | -------- |
| `DeviceButtonMode.hold()` | 按住期间按钮值持续为按下状态 | 档位、刹车、视角控制 |
| `DeviceButtonMode.trigger()` | 按下事件触发后自动复位 | 发射、切换、一次性事件 |

## 设备描述文件

设备描述文件使用 TOML。它定义设备名、轴、按钮、帽子开关以及对应 alias：

```toml
device_name = "Thrustmaster T.16000M"
author = "WindLX"
description = "Thrustmaster T.16000M joystick"

[[axes]]
code = 0
alias = "roll"

[[axes]]
code = 1
alias = "pitch"

[[buttons]]
code = 288
alias = "trigger"
```

仓库内置了若干常见设备描述文件：

- `devices/Thrustmaster/t16000m.toml`
- `devices/Thrustmaster/twcs.toml`
- `devices/Thrustmaster/twcs_with_tfrp.toml`
- `devices/Thrustmaster/ta320.toml`
- `devices/Thrustmaster/tca_qeng.toml`
- `devices/Microsoft X-Box 360/pad.toml`
- `devices/Microsoft X-Box 360/series_sx.toml`

## 与 FlyRuler 模型连接

`fly_stick` 返回的是普通 Python 字典和数值状态，通常在控制循环中转换为模型输入向量：

```python
stick_state = states["stick"].get_alias_axes(stick_desc)

u = model.u.build(
    {
        "u": [
            stick_state["roll"],
            stick_state["pitch"],
            stick_state.get("yaw", 0.0),
            throttle,
        ]
    }
)
```

实际工程中建议在 `fly_stick` 与模型输入之间增加一层归一化、死区、限幅和模式切换逻辑，避免硬件抖动直接进入控制器。

## 相关页面

- [Stick Python API](/api/stick-api)
- [fly_stick 开发](/dev/stick)
- [运行时工具](/guide/runtime)
