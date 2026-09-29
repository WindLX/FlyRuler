---
id: IM-84
kind: fact
group: stick
title: 监控在 Rust tokio 任务中运行并可整批中止
source: packages/fly_stick/src/inner/device_pool.rs:315-387
source_kind: 源码
verification: verified
---

## 事实陈述

`start_monitoring()` 为每个已认领设备 spawn 一个 tokio 任务，以约 10 ms 周期读取 `Joystick::get_state()` 并只写入描述里声明过的 code；另有一个 shutdown 监听任务在收到信号时 abort 全部设备任务。轴与 hat 状态是粘性的，按钮/hat 经 `should_update_input` 去抖，`Trigger` 模式在每次 fetch 后清零按钮寄存器而 `Hold` 保持电平。轮询、去抖与任务生命周期三项都留在 Rust，Python 只调用 fetch/reset/stop。
