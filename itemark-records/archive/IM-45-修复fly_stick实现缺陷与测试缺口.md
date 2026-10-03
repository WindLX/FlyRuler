---
id: IM-45
kind: work
group: stick
title: 修复fly_stick实现缺陷与测试缺口
status: done
completion_note: 设备池生命周期、匹配、完整快照、Trigger与两读进度、取消和单等待窗口均已收敛；原始OSError errno/filename保留，构造/存根/映射/版本检查同步。
completion_evidence: build/reports/release-readiness/project-evidence.json；packages/fly_stick just check/test最终通过，Rust30项、Python8项。确定性回归覆盖stop取消后的join、取消后立即重入、迟到旧guard/旧Trigger消费、Rust完成而Python Future仍pending；真实硬件未测。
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

本轮契约及无硬件回归完成；后续在具备真实设备时验证权限、热断连与Xbox物理映射，不宣称真机已验收。

## 已确认契约

2026-10-02用户明确批准：stop唯一停止入口并等待任务/fd释放；reset重新枚举、唯一名称及可选device_path匹配、预打开全部成功才启动，失败整池清理，运行断连停止整池并报告OSError，显式reset恢复。fetch不占生命周期锁等待，单控制循环允许混用fetch/nowait且读取进度独立，拒绝并发等待。Trigger锁存按下、各入口分别观察一次、多次合并；方向帽持久、仅按下去抖、释放立即、重复事件不误释放；模式切换丢弃旧脉冲但保留真实按键。统一TimeoutError/RuntimeError/LookupError/ValueError/OSError；补数据构造默认值、button_mode直接迁移、分类内code/别名校验及版本门禁。

## 进展

- 2026-10-02：修复设备池停止/重置/失败清理、匹配、完整快照与两读取入口、Trigger/去抖/方向帽、构造和存根契约；取消重入与旧请求吞脉冲均有确定性回归。
- 2026-10-02：取消重入与旧Trigger消费修复已通过Rust29/Python8并本地提交；最终审阅继续核查Python Future交付尚未done的并发窗口，暂保持进行中。
- 2026-10-02：最终wrapper只在旧Python Future完成后接受新等待；新增确定性回归直接调用真实fetch入口。根最终check/test通过（Rust30/Python8），源码/文档及主仓gitlink按规范本地提交。
