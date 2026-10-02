# fly_stick 实现：Rust 设备层与 Python 绑定

这页面向要改动 `packages/fly_stick` 实现的人：Rust 侧管设备访问与状态机，PyO3 绑定把它们暴露成 Python 对象，Python 包只做导出与类型声明。使用方式见 [fly_stick 组件](../../guide/components/fly_stick.md)。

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
  end
  subgraph Core["Rust 设备层"]
    F["inner/device_pool.rs"]
    G["inner/joystick.rs"]
    H["inner/description.rs"]
    I["utils.rs"]
  end
  Kernel["Linux evdev /dev/input"]
  A --> C
  A --> D
  B -.-> C
  C --> F
  D --> G
  F --> G
  F --> H
  C --> I
  G --> Kernel
```

### Rust 设备层与状态机

- `packages/fly_stick/src/inner/joystick.rs` 的 `Joystick::new(device_path)` 打开 evdev `Device` 并设为非阻塞；`get_absinfo()` 把 `ABS_HAT0X`、`ABS_HAT0Y` 归入 hats，其余归 axes，同时记录每个轴的最小值与最大值；`supported_keys()` 全部进 buttons。`get_state()` 消费 `fetch_events()`：按键记 1 或 0，绝对轴按 `(value - min) / (max - min) * 2 - 1` 归一到 `[-1, 1]`，帽按符号取 -1、0 或 1；`WouldBlock` 返回空状态，其他 IO 错误向上抛。
- `packages/fly_stick/src/inner/device_pool.rs` 的 `DevicePool` 在 `reset()` 中枚举设备，按 `desc.device_name` 精确匹配并取第一个命中项，匹配失败只 `warn!` 且不加入设备表；然后按描述 `build_state()` 生成全零的输入寄存器。`start_monitoring()` 为每台设备起一个 10 毫秒轮询任务，收到 shutdown 后对全部任务 `abort()`。`monitor_device` 只更新描述里存在的 code，对按键与帽走去抖判断，轴不做去抖。
- `Trigger` 模式在每次读取后清空按键与帽，`Hold` 模式保留寄存器原值；`fetch()` 以 10 毫秒间隔轮询，直到寄存器与上次不同或超时。
- `DevicePool` 的 `Drop` 是空实现，回收对象前要显式 `await pool.stop()`，否则监控任务与打开的文件描述符不会随对象释放。
- 别名与设备匹配规则在 `packages/fly_stick/src/utils.rs`：有条目 `alias` 时用别名字符串作键，没有时用 `code` 的字符串形式作键。

### Python 绑定与 GIL 边界

- `packages/fly_stick/src/wrapper/device_pool_wrapper.rs` 与 `joystick_wrapper.rs` 中的 `reset`、`fetch`、`stop` 通过 `future_into_py` 返回 awaitable，实际工作在 Tokio 运行时里推进，调用线程不长期持锁。
- `fetch_nowait`、`running`、`devices`、`debounce_time`、`button_mode` 是同步入口，内部用 `get_runtime().block_on(...)` 取 `Arc<Mutex<...>>` 后立即返回，会短暂阻塞调用线程。
- 每个 PyO3 对象用 `Arc<Mutex<...>>` 包住对应的 Rust 结构，Python 侧并发调用由该锁串行化。
- 异常映射：设备打开失败按 `std::io::Error` 的种类映射为 `FileNotFoundError`、`PermissionError` 等 `OSError` 子类；`get_state()` 的失败包装成 `IOError`；设备池的未运行与超时错误在 wrapper 里直接转 `RuntimeError`。
- 导出面在 `packages/fly_stick/src/lib.rs` 的 `#[pymodule] _core` 中逐项注册，`packages/fly_stick/src/fly_stick/__init__.py` 再做一层裸名导出并维护 8 项 `__all__`；`packages/fly_stick/src/fly_stick/_core.pyi` 提供类型存根，它就是 API 参考页的生成来源。

### 设备描述文件契约

- `DeviceDescription` 与 `DeviceItem` 定义在 `packages/fly_stick/src/inner/description.rs`，用 serde 反序列化。顶层 `device_name` 缺省为 `Unknown Device`，`author`、`created`、`description` 可省略，`axes`、`buttons`、`hats` 缺省为空列表；每个条目的 `code` 必填，`alias` 可省略。
- `DeviceDescription.from_toml(path)` 读文件失败抛 `OSError`，解析失败抛 `ValueError`；`build_state()` 按描述生成全零状态，设备池以它为输入寄存器初值。
- 校验只到语法与类型层：不检查 code 重复、不检查 alias 唯一性、不要求 `device_name` 非空，这些都要在数据侧保证。

### 语义边界

- 类型声明与实现必须同步：`_core.pyi` 是 API 参考页的唯一来源，改绑定要同时核对存根、`__init__.py` 的 `__all__` 与 `examples/`。
- evdev 访问与设备生命周期只由 Rust 管理，Python 侧不轮询也不复制底层事件状态机。
- 设备池没有 `close()`，`stop()` 是唯一停止入口；`reset()` 不重新枚举设备，热插拔后要重建设备池。
- 设备描述里的 `code`、`alias` 变化要有解析与映射回归；平台相关测试写明 Linux 与设备权限前提，没有硬件时用 mock 事件。
- 不再引入实验性 UDP 主动侧杆协议；`ActiveSidestick` 系列已整体删除。

## 公开接口

| 分组 | 代表名字 | 说明 |
| --- | --- | --- |
| 设备枚举 | `fetch_connected_joysticks()`、`JoystickInfo` | 列出 evdev 可见设备及其路径与名称 |
| 单设备读取 | `PyJoystick`、`JoystickState` | 读轴、按键与帽，含 `to_dict()` 与别名方法 |
| 设备池 | `PyDevicePool`、`DeviceButtonMode` | 多设备逻辑名、去抖、Trigger 与 Hold 语义 |
| 设备描述 | `DeviceDescription`、`DeviceItem` | TOML 解析、元信息与 code 别名条目 |

逐条签名与成员见 [API 参考](../../api/fly_stick/index.md)，该页由 `cd docs && just api` 从源码 docstring 生成。

## 章节

- [架构与分层](fly_stick/01-architecture.md)：模块划分、调用路径与所有权。
- [实现细节](fly_stick/02-implementation.md)：事件状态机、寄存器、去抖与异步任务。
- [设备描述契约](fly_stick/03-device-description-contract.md)：TOML 字段、serde 默认值与校验边界。
- [扩展点](fly_stick/04-extending.md)：改一处实现要同步哪些文件、怎么验证。
- [接口参考](fly_stick/api.md)：八个公开对象的职责、组合方式与使用边界。

## 扩展点

| 改动目标与源码位置 | 首先验证 |
| --- | --- |
| evdev 归一化与帽判定，`packages/fly_stick/src/inner/joystick.rs` | `cd packages/fly_stick && just _test-rust`；无硬件时用一串 evdev 事件核对 `get_state()` |
| 设备匹配、去抖与 Trigger 语义，`packages/fly_stick/src/inner/device_pool.rs` | `just _test-rust`，再用 `packages/fly_stick/examples/btn_mode.py` 对照两种模式 |
| TOML 字段与别名规则，`packages/fly_stick/src/inner/description.rs` 与 `src/utils.rs` | `just _test-rust` 覆盖 `from_toml_rust` 往返与缺省字段；同步 `packages/fly_stick/devices/` 样本 |
| Python 签名与异常映射，`packages/fly_stick/src/wrapper/` | `cd packages/fly_stick && just check` 与 `just _test-python`；同步 `_core.pyi`、`examples/` 与 `README.md` |
| 公开导出面，`packages/fly_stick/src/lib.rs` 与 `src/fly_stick/__init__.py` | `just _test-python` 核对 `__all__` 与 `_core.pyi`，再跑 `cd docs && just api` |
| 设备描述数据，`packages/fly_stick/devices/` | 用 `fetch_connected_joysticks()` 对照真实设备的 `name` 与数值码 |

## 验证

| 命令 | 覆盖范围 |
| --- | --- |
| `cd packages/fly_stick && just setup` | 同步 dev 依赖并执行 `maturin develop` |
| `cd packages/fly_stick && just fmt` | `cargo fmt` 与 `ruff format` |
| `cd packages/fly_stick && just check` | `cargo fmt --check`、`cargo clippy`、`ruff check`、`ruff format --check`、`mypy` |
| `cd packages/fly_stick && just test` | Rust 单测与重建扩展后的 Python 测试 |
| `cd packages/fly_stick && just _test-rust` | 只跑 Rust 单测：TOML 解析、默认值、别名映射 |
| `cd packages/fly_stick && just _test-python` | 重建扩展后只跑 `packages/fly_stick/tests/` |
| `cd packages/fly_stick && just build` | 构建 release wheel |
| `just check-stick` 与 `just test-stick` | 在仓库根转发到子模块门禁 |
| `cd models/fr_gtm && just test-examples-stick` | 无硬件冒烟实时手柄示例 |
| `cd docs && just api` 与 `just test` | 重新生成 API 参考，并让章节页参与链接与正文门禁 |

## 相关页面

- [fly_stick 组件](../../guide/components/fly_stick.md)：安装、使用范式与排障
- [API 参考](../../api/fly_stick/index.md)：公开签名与成员列表
- [开发者手册](../index.md)：分层与验证入口
