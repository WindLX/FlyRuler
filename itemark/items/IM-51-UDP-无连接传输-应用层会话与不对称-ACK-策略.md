---
id: IM-51
kind: fact
group: proto
title: UDP 无连接传输 + 应用层会话与不对称 ACK 策略
source: packages/fly_ruler_proto/core/src/transport.rs:1-5; packages/fly_ruler_proto/core/README.md:768-773; packages/fly_ruler_proto/arch.md:19-25
source_kind: 源码
verification: verified
---

## 事实陈述

传输层是 UDP（tokio），协议自身无连接；会话由应用层的 `Handshake` / `Heartbeat` 携带的 `client_uuid` 维护，内核 socket 不保存会话状态。ACK 策略刻意不对称：`Handshake` 与 `Heartbeat` 成功返回 ACK，而承载飞行器高频状态的 `state_update` 是 best-effort，v1 不为其做 ACK/重试，版本不匹配才返回错误响应。这条边界让数据平面保持无状态可丢弃、只在会话控制消息上付出可靠性成本。
