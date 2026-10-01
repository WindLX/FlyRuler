# fly_stick 实现：Rust 设备层与 Python 绑定

这页面向要改动 `packages/fly_stick` 实现的人：Rust 侧管设备与网络状态机，PyO3 绑定把它们暴露成 Python 对象，Python 包只做导出与 TOML 描述。使用方式见[fly_stick 组件](../../guide/components/fly_stick.md)。

## 架构原理

```mermaid
flowchart TB
  subgraph Py["Python 侧"]
    A["fly_stick 包公开导出"]
    B["_core.pyi 类型声明"]
  end
  subgraph Wrapper["PyO3 绑定 wrapper/"]
    C["device_pool_wrapper.rs"]
    D["joystick_wrapper.rs"]
    E["active_wrapper.rs"]
  end
  subgraph Core["Rust 设备层"]
    F["inner/device_pool.rs"]
    G["inner/joystick.rs"]
    H["inner/description.rs"]
    I["active.rs"]
  end
  Kernel["Linux evdev /dev/input"]
  Teensy["Teensy 主动侧杆 UDP"]
  A --> C
  A --> D
  A --> E
  B -.-> C
  C --> F
  D --> G
  F --> G
  F --> H
  G --> Kernel
  E --> I
  I --> Teensy
```

### Rust 设备层与状态机

- `packages/fly_stick/src/inner/joystick.rs` 的 `Joystick::new(device_path)` 打开 evdev `Device` 并设为非阻塞；`get_absinfo()` 把 `ABS_HAT0X`、`ABS_HAT0Y` 归入 hats，其余归 axes，同时记录每个轴的最小值与最大值；`supported_keys()` 全部进 buttons。`get_state()` 消费 `fetch_events()`：按键值为 1 记 1、其余记 0；绝对轴按 `(value - min) / (max - min) * 2 - 1` 归一到 `[-1, 1]`，帽按符号取 -1、0 或 1；`WouldBlock` 返回空状态，其他 IO 错误向上抛。
- `packages/fly_stick/src/inner/device_pool.rs` 的 `DevicePool::new(device_descs, debounce_seconds, btn_mode)` 在构造时枚举设备，按 `desc.device_name` 精确匹配并取第一个命中项，匹配失败只 `warn!` 且不加入设备表；随后按描述 `build_state()` 生成全零的 `input_register` 与 `last_input_register`。`reset()` 依次停止监控、重置寄存器、清空按键时间、重新启动监控。`start_monitoring()` 为每台设备起一个 10 毫秒轮询任务，收到 shutdown 后对全部任务 `abort()`。`monitor_device` 只更新描述里存在的 code，对按键与帽走 `should_update_input` 去抖，轴不做去抖。
- Trigger 模式在每次 `fetch_nowait()` 或 `fetch()` 之后调用 `reset_trigger_register()` 清空按键与帽，Hold 模式保留寄存器原值；`fetch()` 以 10 毫秒间隔轮询，直到当前寄存器与上次寄存器不同或超时。
- `DevicePool` 的 `Drop` 为空实现，回收对象前要显式 `await stop()`，否则监控任务与打开的文件描述符不会随对象释放。

### Teensy 网络协议

- 常量定义在 `packages/fly_stick/src/active.rs`：`LOGIC_PACKET_LEN = 3`、`AIRCRAFT_PACKET_LEN = 12`、`STATE_PACKET_LEN = 48`、`IQ24_SCALE = 16_777_216.0`（2 的 24 次方）。
- 上行：`start()` 解析 `teensy_host:command_port`，绑定 `logic_port` 与 `state_port` 两个 UDP socket，命令 socket 绑到 `bind_host:0`。`send_aircraft_state(aoa_rad, elevator_rad, aileron_rad)` 把三个角度编码成 12 字节包发往 `teensy_host:command_port`；未 `start()` 时返回 `NotConnected`。
- 编码：`encode_iq24` 把浮点值乘 2 的 24 次方后按大端有符号 32 位写出，非有限值抛 `InvalidInput`，越界也抛 `InvalidInput`；`decode_state_packet` 对非 48 字节输入抛 `InvalidData`。
- 下行：逻辑包 3 字节依次对应 `ap_enabled`、`active`、`coupling_disconnected`；状态包 48 字节是 12 个 IQ24 字段，顺序为 stick_1 的 roll 与 pitch、stick_2 的 roll 与 pitch，每根轴依次是 `position_rad`、`velocity_rad_s`、`current_a`。
- 过滤与陈旧判定：`accepts_sender` 要求源 IP 等于解析出的 `teensy_host`、源端口等于 `command_port`，长度或发送者不符的包直接丢弃；`snapshot()` 比较最近状态包时间与 `stale_after`，超过阈值即 `stale`，`connected` 只在收到过状态包且未陈旧时为真。

### Python 绑定与 GIL 边界

- `packages/fly_stick/src/wrapper/active_wrapper.rs` 与 `packages/fly_stick/src/wrapper/device_pool_wrapper.rs` 中的 `start`、`stop`、`fetch`、`reset` 通过 `future_into_py` 返回 awaitable，实际工作在 Tokio 运行时里推进，调用线程不长期持锁。
- `fetch_nowait`、`send_aircraft_state`、`running`、`devices`、`debounce_time`、`button_mode` 是同步入口，内部用 `get_runtime().block_on(...)` 取 `Arc<Mutex<...>>` 后立即返回，会短暂阻塞调用线程。
- 每个 PyO3 对象用 `Arc<Mutex<...>>` 包住对应的 Rust 结构，Python 侧并发调用由该锁串行化。
- 异常映射在 `io_to_pyerr`：`TimedOut` 转 `TimeoutError`，`InvalidInput` 与 `InvalidData` 转 `ValueError`，`NotConnected` 转 `RuntimeError`，其余转 `OSError`。设备池的未运行与超时错误在 `packages/fly_stick/src/wrapper/device_pool_wrapper.rs` 里直接转 `RuntimeError`。
- 导出面在 `packages/fly_stick/src/lib.rs` 的 `#[pymodule] _core` 中逐项注册，`packages/fly_stick/src/fly_stick/__init__.py` 再做一层裸名导出并维护 13 项 `__all__`。`packages/fly_stick/src/fly_stick/_core.pyi` 提供类型存根，包内没有 `py.typed` 标记。

### 设备描述文件契约

- `DeviceDescription` 与 `DeviceItem` 定义在 `packages/fly_stick/src/inner/description.rs`，用 serde 反序列化。顶层 `device_name` 缺省为 `Unknown Device`，`author`、`created`、`description` 可省略，`axes`、`buttons`、`hats` 缺省为空列表；每个条目的 `code` 必填，`alias` 可省略。
- `DeviceDescription.from_toml(path)` 读文件失败抛 `IOError`，解析失败抛 `ValueError`；`build_state()` 按描述生成全零状态，设备池以它为输入寄存器初值。
- 别名映射在 `packages/fly_stick/src/utils.rs` 的 `find_by_alias`：有条目 `alias` 时用别名字符串作键，没有 `alias` 时用 `code` 的字符串形式作键；`to_alias_dict()`、`get_alias_axes()`、`get_alias_buttons()`、`get_alias_hats()` 共用这套规则。
- 设备匹配依赖 `device_name` 与 evdev 枚举出的名字完全一致；描述文件与实际硬件不一致时，设备池里会缺少对应逻辑名。

### 语义边界

- 类型声明与实现可能不同步：`packages/fly_stick/src/fly_stick/_core.pyi` 里 `PyDevicePool` 的属性名是 `btn_mode`，运行时属性名是 `button_mode`；`PyJoystick` 的存根不带额外参数，实现也只接受设备路径。改绑定时要同时核对存根。
- evdev 访问与设备生命周期只由 Rust 管理，Python 侧不轮询也不复制底层事件状态机。
- 设备描述里的 `code`、`alias` 变化要有解析与映射回归；平台相关测试写明 Linux 与设备权限前提，没有硬件时用 mock 事件。
- 导出面变化要同步 `packages/fly_stick/src/fly_stick/__init__.py`、`_core.pyi`、`packages/fly_stick/examples/` 与 `packages/fly_stick/README.md`。

## 公开接口

| 分组 | 代表名字 | 说明 |
| --- | --- | --- |
| 设备枚举 | `fetch_connected_joysticks()`、`JoystickInfo` | 列出 evdev 可见设备及其路径与名称 |
| 单设备读取 | `PyJoystick`、`JoystickState` | 读轴、按键与帽，含 `to_dict()` 与别名方法 |
| 设备池 | `PyDevicePool`、`DeviceButtonMode` | 多设备逻辑名、去抖、Trigger 与 Hold 语义 |
| 设备描述 | `DeviceDescription`、`DeviceItem` | TOML 解析、元信息与 code 别名条目 |
| 主动侧杆 | `ActiveSidestick`、`ActiveSidestickConfig`、`ActiveSidestickState` | UDP 遥测、连接与陈旧标记、飞机状态回发 |
| 主动侧杆遥测 | `SidestickStickTelemetry`、`SidestickAxisTelemetry` | 每根杆的滚转与俯仰轴数据 |

逐条签名与成员见 [API 参考](../../api/fly_stick/index.md)，该页由 `just api` 从源码 docstring 生成。

## 扩展点

| 改动目标与源码位置 | 首先验证 |
| --- | --- |
| evdev 归一化与帽判定，`packages/fly_stick/src/inner/joystick.rs` | `cd packages/fly_stick && just test-rust`；无硬件时用一串 evdev 事件核对 `get_state()` |
| 设备匹配、去抖与 Trigger 语义，`packages/fly_stick/src/inner/device_pool.rs` | `cd packages/fly_stick && just test-rust`，再用 `packages/fly_stick/examples/btn_mode.py` 对照两种模式 |
| TOML 字段与别名规则，`packages/fly_stick/src/inner/description.rs` 与 `packages/fly_stick/src/utils.rs` | `just test-rust` 覆盖 `from_toml_rust` 往返与缺省字段；同步 `packages/fly_stick/devices/` 样本 |
| IQ24 编码与包长度，`packages/fly_stick/src/active.rs` | `cd packages/fly_stick && just test-rust`；覆盖大端有符号、48 字节映射与非预期端口过滤 |
| Python 签名与异常映射，`packages/fly_stick/src/wrapper/` | `cd packages/fly_stick && just check` 与 `just test-python`；同步 `_core.pyi`、`examples/` 与 `README.md` |
| 公开导出面，`packages/fly_stick/src/lib.rs` 与 `packages/fly_stick/src/fly_stick/__init__.py` | `cd packages/fly_stick && just test-python`；核对 `__all__` 与 `_core.pyi` |
| 设备描述数据，`packages/fly_stick/devices/` | 用 `fetch_connected_joysticks()` 对照真实设备的 `name` 与数值码 |

## 验证

| 命令 | 覆盖范围 |
| --- | --- |
| `cd packages/fly_stick && just setup` | 同步 dev 依赖并执行 `maturin develop` |
| `cd packages/fly_stick && just fmt` | `cargo fmt` 与 `ruff format` |
| `cd packages/fly_stick && just check` | `cargo fmt --check`、`cargo clippy`、`ruff check`、`ruff format --check`、`mypy` |
| `cd packages/fly_stick && just test-rust` | Rust 单测：IQ24 编解码、状态包映射、UDP 收发与陈旧判定、TOML 解析与默认值 |
| `cd packages/fly_stick && just test-python` | 重新构建扩展后运行 `packages/fly_stick/tests/test_import.py` |
| `cd packages/fly_stick && just build` | 构建 release wheel |
| `cd packages/fly_stick && just pre-commit` | `check`、`test`、`build` 依次执行 |
| `just check-stick` 与 `just test-stick` | 在仓库根转发到子模块门禁 |
| `cd models/fr_gtm && just test-examples-stick` | 无硬件冒烟两个实时手柄示例 |

## 相关页面

- [fly_stick 组件](../../guide/components/fly_stick.md)：安装、使用范式与排障
- [API 参考](../../api/fly_stick/index.md)：公开签名与成员列表
- [开发者手册](../index.md)：分层与验证入口
