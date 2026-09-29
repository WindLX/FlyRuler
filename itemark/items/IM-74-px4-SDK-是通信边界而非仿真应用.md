---
id: IM-74
kind: fact
group: px4
title: px4 SDK 是通信边界而非仿真应用
source: packages/fly_ruler_px4/README.md:3-5
source_kind: 源码
verification: verified
---

## 事实陈述

`fly_ruler_px4` 只负责 PX4 侧的 MAVLink 通信与状态转换，是 FlyRuler 与 PX4 之间的通信边界，不是仿真应用。它不拥有仿真循环、飞行器动力学、执行器映射或实验安全状态机，模型推进、调度与安全策略都留在用户自己的 loop 里。因此 SDK 不隐藏用户的 simulation loop，也不加入具体飞行器 adapter。
