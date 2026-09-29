---
id: IM-78
kind: fact
group: px4
title: 自实现串口 transport 及其实装原因
source: packages/fly_ruler_px4/core/src/transport.rs:15-58
source_kind: 源码
verification: verified
---

## 事实陈述

transport 层对 MAVLink 连接做统一封装：非 `serial:` endpoint 直接走 `mavlink::connect`，`serial:` 走自实现的 `UsbSerialConnection`。后者用 `PeekReader<BufReader>` 与读写分离的双 Mutex 端口，取 20 ms 读超时、1 s 写超时并显式断言 DTR。不用上游 direct-serial transport 的原因是它默认零 I/O 超时：能收到 PX4 帧，但每次主机写入都以 `TimedOut` 失败。
