---
id: IM-2
kind: fact
group: workspace
title: 端到端数据流：建模 → 编译 → 推进 → Parquet → 只读浏览
source: fly_ruler_docs/docs/dev/architecture.md:101-127
source_kind: 源码
verification: verified
---

## 事实陈述

主线数据流是：用户用 `@fr.system` / `fr.connect` 声明拓扑，`PyIrBuilder` 序列化后交给 Rust 七步编译管线，Python CodeGen 后端据此生成 `CompiledModel` 的 `discrete_fn` / `continuous_fn` / `constrain_fn`。仿真推进得到的轨迹由 `Recorder` 落盘为 Parquet 与 json，再由 `fly_ruler_plot` 读取展示；编译产物的拓扑由 `fly_ruler_graph` 读取展示；`fly_ruler_rl` 在同一份 `CompiledModel` 之上提供 `reset` / `step`。整条链路上没有环节回写上游：plot 与 graph 都只是只读消费者。
