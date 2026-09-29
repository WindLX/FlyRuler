---
id: IM-87
kind: fact
group: quad
title: quad 的推力沿机体系 -z
source: models/fr_quad/src/fr_quad/blocks/rotor.py:3-8
source_kind: 源码
verification: verified
---

## 事实陈述

fr_quad 采用 PX4 兼容的 FRD 机体系（+x 前、+y 右、+z 下），因此旋翼推力沿机体系 `-z`，本模型的旋翼不产生横向力。世界量用 NED、机体量用 FRD，四元数 scalar-first 表示 body 相对 NED。刚体与地面接触的载荷都在 FRD 中求和，重力由 Root 从 NED 旋到 FRD 后再并入总力。
