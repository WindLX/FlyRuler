---
id: IM-58
kind: fact
group: std
title: std 三层分工：blocks 库、libs 工具与 runtime 宿主服务
source: packages/fly_ruler_std/src/fly_ruler_std/__init__.py:1-9; packages/fly_ruler_std/src/fly_ruler_std/blocks/__init__.py:1-16; packages/fly_ruler_std/src/fly_ruler_std/runtime/__init__.py:1-15
source_kind: 源码
verification: verified
---

## 事实陈述

`fly_ruler_std` 的公共面分成三层且职责互不重叠：`blocks` 是可组合的仿真 Block 库，按物理/数学类别（physics、continous、discrete、actuator、wind）组织而不是按信号类型；`libs` 是不持有模型状态的数学与工程工具；`runtime` 是围绕 core `CompiledModel` 的宿主侧服务，内部只有 loop / record / trim / linearize 四个互相独立的子包，并在 `runtime/__init__.py` 聚合为唯一对外门面。依赖方向是单向的：runtime 消费 core 编译产物与 blocks，libs 被 blocks 与模型声明复用，三层都不反向依赖模型仓。
