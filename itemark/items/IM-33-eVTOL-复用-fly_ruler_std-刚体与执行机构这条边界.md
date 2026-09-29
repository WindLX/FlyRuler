---
id: IM-33
kind: fact
group: evtol
title: eVTOL 复用 fly_ruler_std 刚体与执行机构这条边界
source: models/fr_evtol/src/fr_evtol/blocks/actuator.py:8
source_kind: 源码
verification: verified
---

## 事实陈述

`fr_evtol` 不自己实现物理与执行机构：作动器由 `eVTOLActuator` 包装 std `SimpleActuator`，刚体六自由度方程由 std `RigidBody6DOFQuaternion` 提供。模型侧只给出四通道 SI 限幅/增益参数与质量、惯量参数，饱和、限速与状态积分都归 std。这条边界使 fr_evtol 与 fr_f16 共享同一套 std 实现，模型差异被限制在参数与待补的力/力矩映射上。
