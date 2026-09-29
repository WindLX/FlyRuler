---
id: IM-86
kind: fact
group: quad
title: QuadSystem 只装配子系统，刚体 EOM 与地面接触复用 std
source: models/fr_quad/src/fr_quad/system.py:1-8
source_kind: 源码
verification: verified
---

## 事实陈述

`QuadSystem` 只负责装配物理子系统与连接信号；刚体动力学、SO(3) 积分以及地面接触都复用 `fly_ruler_std` 的 `RigidBody6DOFQuaternion` 与 `GroundContact`，模型内不复制 EOM。机体系载荷在 Root 处相加后送入刚体：气动力/力矩、地面力/力矩与按 DCM 旋到 FRD 的重力项。这条边界让 fr_quad 与其它模型共享同一套刚体数值行为。
