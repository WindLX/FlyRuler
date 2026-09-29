---
id: IM-76
kind: fact
group: px4
title: 连接与心跳生命周期由 Rust 后台线程独占
source: packages/fly_ruler_px4/README.md:66
source_kind: 源码
verification: verified
---

## 事实陈述

连接与心跳生命周期由 Rust 拥有的后台循环独占：两个客户端都以 1 Hz 发送 `MAV_TYPE_GCS` 心跳，telemetry 侧还在同一条链路循环里重发流请求并按发布率写出状态。Python 从不调度、泵或等待心跳流量，SDK 也故意不提供异步客户端门面。上层因此只处理同步的构造、snapshot 与 send API，不会与后台线程争抢连接。
