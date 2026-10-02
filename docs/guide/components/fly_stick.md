# fly_stick：接入真实飞行手柄

`fly_stick` 是 Linux 下的操纵杆输入库，发行名为 `fly-stick`，导入名为 `fly_stick`。Rust 与 PyO3 负责打开 evdev 设备、维护事件状态机与按键去抖；Python 侧暴露设备对象、TOML 设备描述与多设备状态池。把真实手柄接进 FlyRuler 仿真时，底层输入读取与轴归一化都由这个包承担。

使用前提：

- 输入后端只在 Linux 上编译。`fly_stick._core` 在 `packages/fly_stick/src/lib.rs` 中以 `#[cfg(target_os = "linux")]` 条件编译，其他平台上导入 `fly_stick` 会失败。
- 设备节点位于 `/dev/input/event*`，当前用户需要有读取权限（常见做法是加入 `input` 组，或为设备配置 udev 规则）。
- 需要 Python 3.12+；wheel 是 abi3 产物，最低可加载到 CPython 3.9。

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

这个包不包含飞行器模型、控制器或可视化；它把物理手柄的状态读成归一化数值，供模型示例映射成控制指令。

## 安装

发行名 `fly-stick`，wheel 由 maturin 构建，只发布 Linux 平台产物：

```bash
pip install fly-stick
```

在源码仓库里工作时，用包目录的 justfile 同步依赖并把扩展模块装进当前虚拟环境：

```bash
cd packages/fly_stick
just setup
```

`just setup` 执行 `uv sync --group dev` 与 `uv run maturin develop`。模型侧示例通过 editable 依赖使用这个包，例如 `cd models/fr_gtm && just setup-stick`；它只在一次性临时环境里安装，不改模型仓的持久依赖。

导入名与发行名不同：

```python
import fly_stick

print(fly_stick.__all__)
```

## 章节

- [安装与验证](fly_stick/01-install.md)：发行名、wheel 形态、`just setup` 与无硬件自检。
- [枚举设备](fly_stick/02-enumerate-devices.md)：`fetch_connected_joysticks()` 的枚举范围、权限与异常。
- [设备描述](fly_stick/03-device-description.md)：TOML 结构与 `DeviceDescription` 的字段、校验边界。
- [设备池](fly_stick/04-device-pool.md)：`PyDevicePool` 的生命周期、两个读取接口与状态语义。
- [按键模式](fly_stick/05-button-modes.md)：`Hold` 与 `Trigger` 的差别、去抖与帽开关。
- [接入模型](fly_stick/06-model-integration.md)：把轴映射成模型输入、在仿真循环里取状态。
- [排障](fly_stick/07-troubleshooting.md)：按现象定位到具体环节。

## 使用范式

写一份设备描述，把逻辑名与物理设备对上：

```toml
device_name = "Thrustmaster T.16000M"
author = "WindLX"
created = "2025-06-16"
description = "Thrustmaster T.16000M Device Description File"

[[axes]]
code = 0
alias = "ABS_X"

[[buttons]]
code = 288
alias = "BTN_TRIGGER"
```

`device_name` 要与 `fetch_connected_joysticks()` 返回的 `JoystickInfo.name` 精确一致，设备池据此匹配物理设备；省略 `device_name` 时取默认值 `Unknown Device`。仓库自带 `packages/fly_stick/devices/` 下的描述文件，覆盖 Thrustmaster T.16000M、TCA Q-Eng、TWCS、T.A320 与 Microsoft X-Box 360 手柄。

用设备池同时管理多个设备：

```python
import asyncio

from fly_stick import DeviceDescription, PyDevicePool


async def main() -> None:
    desc = DeviceDescription.from_toml("devices/Thrustmaster/t16000m.toml")
    pool = PyDevicePool(device_descs={"stick": desc}, debounce_seconds=0.1)
    devices = await pool.reset()
    if "stick" not in devices:
        return

    state = pool.fetch_nowait()["stick"]
    print(state.get_alias_axes(desc).get("ABS_X"))
    await pool.stop()


asyncio.run(main())
```

`reset()` 启动后台监控并返回逻辑名到设备信息的映射；匹配失败只在日志里给出 warning，不会抛错。`fetch_nowait()` 立即返回最近状态，`await pool.fetch()` 等到状态变化或超时。轴的值域是 `[-1, 1]`，按键是 0 或 1，帽是 -1、0 或 1。

读取单个设备节点：

```python
from fly_stick import PyJoystick, fetch_connected_joysticks

for info in fetch_connected_joysticks():
    print(info.path, info.name)

joystick = PyJoystick("/dev/input/event3")
print(joystick.get_state().to_dict())
```

`get_state()` 返回的是本次调用读到的事件，设备静止时三个映射为空；路径不存在抛 `FileNotFoundError`，权限不足抛 `PermissionError`。

## 示例

`packages/fly_stick/examples/` 下按由简到繁的顺序排列：

- `single_device.py` 与 `multi_device.py`：枚举设备并读取单台或多台设备的实时状态。
- `device_pool.py`、`device_pool_block.py`：设备池的阻塞读取与仿真循环里的非阻塞读取。
- `btn_mode.py`、`alias.py`：按键语义与别名读取。
- `describe_device.py`、`errors.py`、`pool_lifecycle.py`：不依赖硬件的描述文件、异常解剖与生命周期演示。
- 阅读顺序与运行命令见 `packages/fly_stick/examples/README.md`。

模型侧示例：

- `models/fr_gtm/examples/fly_stick_gtm.py`：用 T16000 闭环驾驶 GTM；先 `cd models/fr_gtm && just setup-stick`，再 `just example-fly-stick`。
- `models/fr_f16/examples/fly_stick_f16.py`：闭环驾驶 F-16；在 `models/fr_f16` 下用 `just example-fly-stick` 运行。
- 无硬件冒烟：`cd models/fr_gtm && just test-examples-stick`。

## 排障

| 现象 | 先查什么 |
| --- | --- |
| 导入 `fly_stick` 报缺少 `_core` | 平台是否为 Linux；`_core` 只在 Linux 目标下编译 |
| 打开设备抛 `FileNotFoundError` 或 `PermissionError` | 路径是否存在；`/dev/input/event*` 的读权限 |
| 设备池里没有对应的逻辑名 | TOML 的 `device_name` 与枚举出的 `name` 是否精确一致；匹配失败只记 warning |
| 按键连续触发或抖动 | `debounce_seconds` 的取值；Trigger 与 Hold 语义是否选对 |
| `fetch_nowait()` 抛 `RuntimeError` | 是否先 `await pool.reset()` 启动了监控 |

## 相关页面

- [fly_stick 实现](../../dev/components/fly_stick.md)：Rust 设备层、公开接口与扩展点
- [API 参考](../../api/fly_stick/index.md)：公开签名与成员列表
- [用户手册](../index.md)：安装与任务入口
- [术语表](../glossary.md)：术语在仓库中的统一用法
