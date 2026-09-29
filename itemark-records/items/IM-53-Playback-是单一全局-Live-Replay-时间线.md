---
id: IM-53
kind: fact
group: proto
title: Playback 是单一全局 Live/Replay 时间线
source: packages/fly_ruler_proto/core/src/playback.rs:13-45
source_kind: 源码
verification: verified
---

## 事实陈述

`PlaybackController` 维护的是一条全局时间线而非每机各自的时间线：Live 模式下每架飞行器解析到自己最新收到的状态，ReplayPaused / ReplayPlaying 则把所有飞行器解析到同一历史 cursor，因而多机帧天然对齐。时间线的步进单位刻意区分 sample（全局唯一的状态时间戳）与 event（全局唯一生命周期与自定义事件时间戳），方向分 previous/next；所有绑定与管理客户端共享同一份可序列化的 playback 快照。
