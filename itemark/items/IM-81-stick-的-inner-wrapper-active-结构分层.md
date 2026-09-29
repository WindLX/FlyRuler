---
id: IM-81
kind: fact
group: stick
title: stick 的 inner / wrapper / active 结构分层
source: packages/fly_stick/src/lib.rs:1-29
source_kind: 源码
verification: verified
---

## 事实陈述

`fly_stick` 的 Rust 侧按职责分四块：`inner` 拥有 evdev 设备、设备描述、设备池与事件状态机；`wrapper` 是这些对象的 PyO3 暴露层；`active` 是独立的主动侧杆 UDP 链路；`utils` 提供共享的 joystick 信息/状态与别名映射。`lib.rs` 的 `#[pymodule] _core` 是所有 Python 可见符号的单一注册点，整个扩展只在 `target_os = "linux"` 下编译。上层 Python 包因此没有任何可执行逻辑，只重导出 `_core`。
