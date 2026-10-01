# Stick Python API

`fly_stick` 提供 Linux joystick / gamepad 输入读取接口。公开 API 从 `fly_stick` 包直接导入。

```python
from fly_stick import (
    DeviceButtonMode,
    DeviceDescription,
    DeviceItem,
    JoystickInfo,
    JoystickState,
    PyDevicePool,
    PyJoystick,
    fetch_connected_joysticks,
)
```

## 函数

### `fetch_connected_joysticks()`

```python
fetch_connected_joysticks() -> list[JoystickInfo]
```

枚举当前连接的输入设备，返回设备路径和设备名称。通常用于发现 `/dev/input/event*` 设备，再传给 `PyJoystick`。

## 单设备

### `PyJoystick`

```python
joystick = PyJoystick(device_path)
state = joystick.get_state()
```

| 成员                           | 说明             |
| ------------------------------ | ---------------- |
| `PyJoystick(device_path: str)` | 打开单个输入设备 |
| `get_state() -> JoystickState` | 读取当前状态     |

## 设备池

### `PyDevicePool`

```python
pool = PyDevicePool(
    device_descs={"stick": desc},
    debounce_seconds=0.1,
    btn_mode=DeviceButtonMode.trigger(),
)
```

| 成员                                | 说明                           |
| ----------------------------------- | ------------------------------ |
| `await reset()`                     | 初始化设备池并启动后台读取任务 |
| `fetch_nowait()`                    | 非阻塞读取最新状态             |
| `await fetch(timeout_seconds=None)` | 等待状态更新，可设置超时       |
| `await stop()`                      | 停止设备池并释放资源           |
| `devices`                           | 已绑定设备信息                 |
| `debounce_time`                     | debounce 时间                  |
| `btn_mode`                          | 当前按钮模式，可读写           |

使用 `fetch()` 或 `fetch_nowait()` 前必须先调用 `await reset()`。

## 数据结构

### `JoystickInfo`

| 字段   | 类型  | 说明               |
| ------ | ----- | ------------------ |
| `path` | `str` | 设备路径           |
| `name` | `str` | 系统报告的设备名称 |

### `JoystickState`

| 字段      | 类型               | 说明                             |
| --------- | ------------------ | -------------------------------- |
| `axes`    | `dict[int, float]` | 轴状态，按事件 code 索引         |
| `buttons` | `dict[int, int]`   | 按钮状态，按事件 code 索引       |
| `hats`    | `dict[int, int]`   | hat / POV 状态，按事件 code 索引 |

方法：

| 方法                      | 说明                    |
| ------------------------- | ----------------------- |
| `to_dict()`               | 转为按 code 索引的字典  |
| `to_alias_dict(desc)`     | 转为按 alias 索引的字典 |
| `get_alias_axes(desc)`    | 只返回轴 alias          |
| `get_alias_buttons(desc)` | 只返回按钮 alias        |
| `get_alias_hats(desc)`    | 只返回 hat alias        |

### `DeviceDescription`

设备描述包含设备名、作者、创建时间、描述、轴、按钮和 hat 列表。

```python
desc = DeviceDescription.from_toml("devices/Thrustmaster/t16000m.toml")
state = desc.build_state()
```

| 成员                   | 说明                             |
| ---------------------- | -------------------------------- |
| `from_toml(toml_file)` | 从 TOML 文件加载设备描述         |
| `build_state()`        | 根据描述生成默认 `JoystickState` |

### `DeviceItem`

```python
DeviceItem(code: int, alias: str | None = None)
```

用于描述单个 axis / button / hat。

### `DeviceButtonMode`

```python
DeviceButtonMode.trigger()
DeviceButtonMode.hold()
```

| 模式        | 说明                     |
| ----------- | ------------------------ |
| `trigger()` | 按下事件被消费后复位     |
| `hold()`    | 按住期间持续保持按下状态 |

## 示例

```python
import asyncio
from fly_stick import DeviceDescription, PyDevicePool


async def main():
    desc = DeviceDescription.from_toml("devices/Thrustmaster/t16000m.toml")
    pool = PyDevicePool({"stick": desc})

    await pool.reset()
    try:
        states = await pool.fetch(timeout_seconds=1.0)
        axes = states["stick"].get_alias_axes(desc)
        print(axes)
    finally:
        await pool.stop()


asyncio.run(main())
```

## 相关页面

- [Stick 工具](/guide/stick)
- [fly_stick 开发](/dev/stick)
