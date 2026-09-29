---
id: IM-60
kind: fact
group: std
title: 固定步长调度契约：SyncLoop / AsyncRealtimeLoop 与阶段顺序
source: packages/fly_ruler_std/src/fly_ruler_std/runtime/loop/task.py:31-38,64; packages/fly_ruler_std/src/fly_ruler_std/runtime/loop/runner.py:67,137; packages/fly_ruler_std/src/fly_ruler_std/runtime/loop/context.py:7-21
source_kind: 源码
verification: verified
---

## 事实陈述

runtime 的仿真循环有两套共享同一套调度元数据的实现：`SyncLoop` 是确定性固定步长循环，`AsyncRealtimeLoop` 是 best-effort asyncio 软实时循环，两者都按 `LoopTask` 的 (stage, order, name) 排序、把 `rate_hz` 折算成步数间隔、并校验 `wait_for` 依赖与重名任务。`DEFAULT_STAGE_ORDER` 固定了标准仿真阶段序列 input → control → dynamics → sensor → io → record；任务把模型状态写在共享的 `SimulationContext`（dt/time/step/wall_time/state/data）上，循环本身只推进时间、统计 LoopStats 与停止条件，不知道任何模型细节。
