---
id: IM-77
kind: fact
group: px4
title: Proto 生命周期用单一 zero-based 源时间轴
source: packages/fly_ruler_px4/README.md:53
source_kind: 源码
verification: verified
---

## 事实陈述

telemetry 客户端与 FlyRuler Proto 服务端之间只有一条 zero-based 源时间轴：aircraft spawn 发布在 `0.0`，之后 state 与 telemetry 都取 bridge 启动以来的单调 elapsed 秒，despawn 沿用同一基准。FlyRuler 服务端的 freshness 依据收包时间判定，而不是把这条仿真时间轴与 Unix 墙钟比较。MAVLink 重连不会重置该时间轴，只会暂停发布陈旧状态。
