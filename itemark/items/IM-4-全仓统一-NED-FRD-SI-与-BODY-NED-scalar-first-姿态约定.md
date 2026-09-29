---
id: IM-4
kind: fact
group: workspace
title: 全仓统一 NED / FRD / SI 与 BODY→NED scalar-first 姿态约定
source: fly_ruler_docs/docs/guide/blocks/physics/rigid-body-6dof.md:42-43; packages/fly_ruler_core/docs/ARCHITECTURE.md:252
source_kind: 源码
verification: verified
---

## 事实陈述

全仓统一约定：位置与重力用 NED（第三轴 Down 为正），机体系用 FRD，物理量用 SI 单位。姿态统一用 BODY→NED 的 scalar-first 四元数 `[w, x, y, z]` 或等价的 row-major 旋转矩阵，`fly_ruler_core` 按状态 shape 在编译期选定表示，并为两种表示提供同一套 3 维 body-frame 切空间导数。各模型的执行器、气动、传感器与接触模型都必须先换算到这套约定，再接入共享的动力学。
