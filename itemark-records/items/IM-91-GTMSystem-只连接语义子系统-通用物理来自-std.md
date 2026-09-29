---
id: IM-91
kind: fact
group: gtm
title: GTMSystem 只连接语义子系统，通用物理来自 std
source: models/fr_gtm/src/fr_gtm/system.py:1-8
source_kind: 源码
verification: verified
---

## 事实陈述

`GTMSystem` 在 Root 层只连接语义子系统：std 的 `SimpleActuator`、刚体 6-DOF 积分、风块与可选 `GroundContact`，加上 GTM 自己的 aero、engine、mass、sensor。GTM 特有的表序、符号与单位约定留在各自 block 内，Root 只按语义端口接线，不复制通用物理。气动、发动机、重力与地面载荷在 Root 处汇总后送入刚体，质量控制惯量、重力与加速度计比力。
