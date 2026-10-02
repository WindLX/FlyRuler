---
id: IM-45
kind: work
group: stick
title: 修复fly_stick实现缺陷与测试缺口
status: todo
completion_note: ''
completion_evidence: ''
parent: IM-1
---

## 目标

修掉文档核对期间在 `packages/fly_stick` 里发现的行为缺陷，并补上缺失的回归测试。这些改动会改变运行时行为，因此与文档重整分开处理。

## 缺陷清单

- **类型存根与实现不一致**：`src/fly_stick/_core.pyi` 的 `JoystickInfo.__init__` 声明了构造参数，但 Rust 侧 `JoystickInfo` 没有 `#[pymethods]`/`#[new]`；`DeviceItem.alias` 的存根默认值与 Rust 构造函数不一致；构造参数 `btn_mode` 与属性 `button_mode` 的命名要统一说明。
- **Rust docstring 示例不可运行**：`src/utils.rs` 里 `JoystickState` 的文档示例直接给只读字段赋值，照抄会抛 `AttributeError`；生成的 API 页直接继承这段错误示例。
- **两个 fetch API 互相干扰**：`fetch_nowait()` 会把本轮输入写入共享的 `last_input_register`，吞掉 `await fetch()` 正在等待的变化；`DeviceButtonMode.Trigger` 模式还会顺带清零帽开关。
- **静默失败链**：设备名不匹配时只 `warn!` 后继续，不向 Python 报错；`monitor_device` 打开设备失败后该设备永久静止且无通知。
- **生命周期**：`impl Drop for DevicePool` 里 spawn 的是空 future，析构不清理后台任务；没有 `close()`；`reset()` 不重新枚举设备，热插拔后无法恢复。
- **测试缺口**：`src/inner/joystick.rs`、`src/inner/device_pool.rs`、`src/utils.rs` 与 `src/wrapper/*.rs` 没有单元测试，别名映射与设备匹配的回归完全缺失。
- **打包与数据**：`pyproject.toml` 的运行时依赖 `rich`、`toml` 包内未使用（`rich` 仅示例用到），dev 组与运行时对 `rich` 的下限不一致；`devices/` 下 `twcs.toml` 与 `twcs_with_tfrp.toml` 的 `device_name` 同名；`Cargo.toml` 与 `pyproject.toml` 的版本号没有一致性校验。
**新增（2026-05 文档核对）**：`src/fly_stick/_core.pyi:403` 声明设备池停止后 `fetch()` 抛 `RuntimeError`，实现返回陈旧快照（`src/inner/device_pool.rs:216`）；`_core.pyi:28` 把 `JoystickState` 描述为完整状态，实际只含本次事件涉及的 code；`devices/Microsoft X-Box 360/series_sx.toml:16,:28` 的 code 2 与 code 5 别名都是 `ABS_RZ`，`to_alias_dict()` 静默合并（`src/inner/description.rs` 不校验别名唯一性）；`devices/Thrustmaster/twcs.toml` 与 `twcs_with_tfrp.toml` 的 `device_name` 同名，同名设备只有一个能绑定且绑定顺序不保证。

## 验收

- 存根与实现逐条对齐，`pyright`/`mypy` 能通过；文档示例可复制运行。
- 共享寄存器的语义在文档与实现里一致，或两个 fetch API 各自独立。
- 设备匹配失败与设备打开失败有明确的 Python 可见反馈。
- 别名映射、设备匹配、去抖与触发模式有 Rust 单元测试覆盖。
- `cd packages/fly_stick && just check && just test` 通过。

## 当前下一步

等 IM-44 的文档定稿后逐条处理；每条改动都要在 `docs/` 对应章节同步。
