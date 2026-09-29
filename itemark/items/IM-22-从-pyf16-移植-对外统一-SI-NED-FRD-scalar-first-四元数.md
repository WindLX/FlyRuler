---
id: IM-22
kind: fact
group: f16
title: 从 pyf16 移植：对外统一 SI/NED/FRD/scalar-first 四元数
source: models/fr_f16/src/fr_f16/system.py:1
source_kind: 源码
verification: verified
---

## 事实陈述

`fr_f16` 是 HIFI F-16 的顶层 SI plant，对外统一 NED 导航、FRD 机体轴与 scalar-first 四元数，四元数表示机体相对 NED 的姿态。HIFI 气动表保留 pyf16/NASA 的原始轴顺序与单位，只在气动查表边界做换算。职责划分上，`fly_ruler_std` 拥有风修正与刚体动力学，模型专属块拥有 F-16 气动表、作动器、质量不确定性、推进与文档化的传感器向量。
