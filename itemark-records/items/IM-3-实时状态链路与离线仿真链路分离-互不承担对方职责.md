---
id: IM-3
kind: fact
group: workspace
title: 实时状态链路与离线仿真链路分离，互不承担对方职责
source: fly_ruler_docs/docs/dev/architecture.md:81; fly_ruler_docs/docs/dev/architecture.md:120-122
source_kind: 源码
verification: verified
---

## 事实陈述

实时遥测、监控和会话回放统一由 `fly_ruler_proto` 提供，它管理实时飞行器状态流，既可配合 FlyRuler 模型使用，也可作为独立状态中间件运行。`fly_ruler_plot` 只读取 `Recorder` 落盘的 Parquet 记录，不维护 live sample 通道。两者的分工边界是"跨进程/跨系统的实时状态流"与"进程内模型仿真的落盘结果"：需要实时性走 proto，需要事后分析走 plot。
