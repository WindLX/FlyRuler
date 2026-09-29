---
id: IM-50
kind: fact
group: proto
title: core 模块分层与 KernelRuntime 唯一编排入口
source: packages/fly_ruler_proto/core/src/lib.rs:9-31; packages/fly_ruler_proto/core/src/kernel.rs:1-4
source_kind: 源码
verification: verified
---

## 事实陈述

core crate 按职责切成 transport（UDP 收发与会话原语）、store（内存时序存储与持久化）、playback（全局 Live/Replay 时间线）、cursor（cursor 房间快照组装与只读订阅客户端）、management（HTTP/WebSocket 管理 API，内部再分 gate/routes/series/workspace/server）以及 attitude、events、config、logging 等横切模块，`utils` 被显式标为 crate 私有、不属于对外契约。`KernelRuntime` 是唯一的编排入口：它持有 store、runtime config、playback 控制器与 cursor 流运行时，把 transport 接收循环、会话策略、ingestion 与 management server 的启停串成一条生命周期。server 二进制与 Godot binding 都只与 `KernelRuntime` 交互，不各自驱动这些子系统。
