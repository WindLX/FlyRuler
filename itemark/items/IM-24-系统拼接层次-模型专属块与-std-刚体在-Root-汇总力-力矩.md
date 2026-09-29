---
id: IM-24
kind: fact
group: f16
title: 系统拼接层次：模型专属块与 std 刚体在 Root 汇总力/力矩
source: models/fr_f16/src/fr_f16/system.py:89
source_kind: 源码
verification: verified
---

## 事实陈述

`F16System` 在 Root 层组合模型专属块（wind / mass / aero / propulsion / lef / sensor / actuator）与 `fly_ruler_std` 的 `RigidBody6DOFQuaternion`（eom）。气动、推进与重力的力/力矩在 Root 处相加后送入 eom 的 force/moment 输入，重力项由 Root 依据 eom DCM 与当前质量计算，不在 eom 内部实现。地面接触是可选子系统，默认关闭以保持 pyf16 兼容的系统拓扑与向量布局。
