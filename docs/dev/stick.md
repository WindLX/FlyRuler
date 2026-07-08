# fly_stick

`fly_stick` 是 FlyRuler 的 Linux 输入设备工具包。它以 Rust + PyO3 实现底层 `evdev` 读取能力，并向 Python 暴露 `PyJoystick`、`PyDevicePool` 和设备描述类型。

## 组件定位

`fly_stick` 位于 `toolkit/fly_stick`，职责是把真实硬件输入转换成 Python 可消费的结构化状态。它和 `fly_ruler_core` / `fly_ruler_std` 没有编译期依赖；通常作为仿真循环、硬件在环或外部可视化程序的输入源。

## 目录结构

| 路径 | 职责 |
| ---- | ---- |
| `src/lib.rs` | PyO3 扩展模块入口 |
| `src/inner/` | 纯 Rust 设备逻辑，不直接依赖 PyO3 |
| `src/wrapper/` | Python wrapper 层 |
| `src/utils.rs` | `JoystickInfo`、`JoystickState`、`DeviceButtonMode` 等共享类型 |
| `src/fly_stick/` | Python 包入口与 `.pyi` 类型声明 |
| `devices/` | 内置设备 TOML 描述 |
| `examples/` | 单设备、多设备、设备池、alias 和按钮模式示例 |
| `figures/` | 设备按键映射图 |

## Rust 层

核心逻辑分为三块：

- `description.rs`：解析 TOML 设备描述，定义轴、按钮、hat 的 code 与 alias。
- `joystick.rs`：打开单个 `/dev/input/event*` 设备，读取 `evdev` 事件并更新 `JoystickState`。
- `device_pool.rs`：管理多个逻辑设备，为每个设备启动异步任务，维护共享输入寄存器，并支持 debounce、trigger / hold 按钮语义。

## Python 绑定

Python 包通过 `fly_stick._core` 暴露 Rust extension，`src/fly_stick/__init__.py` 重新导出公开符号。`_core.pyi` 维护类型声明，文档和示例应以 `.pyi` 中的公开接口为准。

主要类型：

- `PyJoystick`
- `PyDevicePool`
- `JoystickInfo`
- `JoystickState`
- `DeviceDescription`
- `DeviceItem`
- `DeviceButtonMode`

## 并发模型

`PyDevicePool.reset()` 初始化设备池并启动后台读取任务；`fetch()` 等待状态更新，`fetch_nowait()` 返回最新状态。停止设备池时应调用 `await pool.stop()`，确保后台任务和设备句柄被释放。

按钮模式由 `DeviceButtonMode` 控制：

- `hold`：按住期间保持按下状态。
- `trigger`：按下事件被消费后复位。

## 平台约束

`fly_stick` 当前只支持 Linux。底层依赖 `evdev`，因此新增平台支持时应添加独立 backend，而不是在现有 Linux 路径中混入 Windows/macOS API。

维护约束：

- `evdev` 相关代码应保持 Linux-only。
- 修改公开 Python 接口时同步更新 `_core.pyi`、示例和文档。
- 新增设备描述时同时检查 alias 命名，避免和现有示例的语义冲突。

## 开发命令

```bash
cd toolkit/fly_stick
uv sync
uv run maturin develop
cargo test
uv run pytest
uv run maturin build --release
```

Rust 格式与 lint：

```bash
cargo fmt
cargo clippy
```

Python 侧当前只有薄 re-export 层；除非新增非平凡 Python 逻辑，否则不要求单独的 ruff / mypy 配置。

## 相关页面

- [Stick 工具](/guide/stick)
- [Stick Python API](/api/stick-api)
- [系统架构](/dev/architecture)
