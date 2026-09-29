---
id: IM-56
kind: term
group: proto
title: cursor 房间流
aliases: cursor room; 房间流
source: packages/fly_ruler_proto/arch.md:147-154; packages/fly_ruler_proto/core/src/cursor.rs:1
---

## 定义

cursor 房间流（cursor room）是 FlyRuler 0.4.0 的多机实时订阅模型：服务端按统一 cursor 把权威多机快照与可靠事件批次分片下发给只读订阅者，使同一房间内的客户端在同一时间参考系上看到一致的多机状态。
