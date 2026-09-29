---
id: IM-80
kind: fact
group: stick
title: stick 的 Rust 拥有设备访问与生命周期
source: packages/fly_stick/AGENTS.md:13
source_kind: 源码
verification: verified
---

## 事实陈述

`fly_stick` 是 Linux evdev 操纵杆输入库，evdev 设备访问与设备生命周期完全由 Rust 侧拥有，Python 包只重导出 PyO3 类型并提供 TOML 设备描述。Python 不轮询设备、也不复制底层事件状态机，所有采样都发生在 Rust 的 tokio 任务里。PyO3 异步对象可显式 stop/close，任务退出不泄漏 fd 或 Tokio task。
