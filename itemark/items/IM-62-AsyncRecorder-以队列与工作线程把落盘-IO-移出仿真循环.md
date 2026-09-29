---
id: IM-62
kind: fact
group: std
title: AsyncRecorder 以队列与工作线程把落盘 IO 移出仿真循环
source: packages/fly_ruler_std/src/fly_ruler_std/runtime/record/async_recorder.py:16,33; packages/fly_ruler_std/src/fly_ruler_std/runtime/record/loader.py:22
source_kind: 源码
verification: verified
---

## 事实陈述

`AsyncRecorder` 把记录动作从仿真循环中解耦出来：值在进入队列之前就被归一化并拷贝，工作协程只把扁平 numpy 数组转交给 `Recorder`，Parquet 写入另跑在线程里，因此慢磁盘不会阻塞步进。队列满时按显式 `DropPolicy`（raise / drop_newest / drop_oldest）处理而非静默丢弃，`Loader` 则反向按 Parquet + metadata 重建带索引与时间过滤的信号访问，两者共同构成"仿真不等待 IO、事后可回读"的边界。
