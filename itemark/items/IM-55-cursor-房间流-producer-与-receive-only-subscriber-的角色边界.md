---
id: IM-55
kind: fact
group: proto
title: cursor 房间流：producer 与 receive-only subscriber 的角色边界
source: packages/fly_ruler_proto/core/src/cursor.rs:1-25; packages/fly_ruler_proto/arch.md:147-163
source_kind: 源码
verification: verified
---

## 事实陈述

0.4.0 的 cursor 房间流把参与者分成 producer（上传飞行器状态与事件）与 receive-only 的 cursor subscriber（只消费权威多机帧与可靠事件基线），两端没有 lobby、认证、加密、NAT 穿透、relay 或 client prediction。cursor 载荷经 UDP 按固定字节分片、接收侧重组并在超时后丢弃，因此高频帧是 best-effort，而事件批次通过 ACK 与重传保证可靠；Godot binding 在 client 角色不拥有 store 与 management service，只把 room server 发来的不可变 cursor 帧发布为本进程快照。
