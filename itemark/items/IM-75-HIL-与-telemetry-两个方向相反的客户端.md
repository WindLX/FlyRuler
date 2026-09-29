---
id: IM-75
kind: fact
group: px4
title: HIL 与 telemetry 两个方向相反的客户端
source: packages/fly_ruler_px4/README.md:9-19
source_kind: 源码
verification: verified
---

## 事实陈述

SDK 提供两个方向相反、互不复用的客户端。`Px4HilClient` 持一个不可重连的 HITL 连接：构造时在 Rust 里等 PX4 首个 heartbeat，之后向 PX4 注入独立采样的 IMU/磁力计/气压计/空速/GPS（打包为 `HIL_SENSOR`/`HIL_GPS`），heartbeat 丢失即断开且后续发送失败。`Px4TelemetryClient` 则是可重连的 MAVLink 接收端加一个 FlyRuler Proto aircraft client：它把收到的 PX4 状态按配置映射后发布为 aircraft state 与 telemetry，重连期间停止发布陈旧状态但保留 aircraft UUID，关闭时 despawn。
