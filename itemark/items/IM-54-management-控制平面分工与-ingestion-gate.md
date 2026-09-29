---
id: IM-54
kind: fact
group: proto
title: management 控制平面分工与 ingestion gate
source: packages/fly_ruler_proto/core/src/management.rs:1-13; packages/fly_ruler_proto/core/README.md:781-783
source_kind: 源码
verification: verified
---

## 事实陈述

management 层把管理 API 与持久化操作编排拆成五个子模块：gate 提供维护期短暂暂停高频 ingestion 的 `IngestionGate`，routes 处理 HTTP/WebSocket 路由，series 负责 Series 目录与查询，workspace 负责 workspace 快照存储，server 持有 Axum 运行时与共享应用状态，因此持久化、回放控制与绘图查询可以各自演进。管理面是控制平面——仅 loopback 的 HTTP 加只读 WebSocket 快照，不承载实时数据平面；core 自身不做 UI replay、渲染插值或模型绑定，这些职责留给 consumer。
