---
id: IM-96
kind: fact
group: gtm
title: gtm 气动块保持 gtm_ad 表序与单位转换
source: models/fr_gtm/src/fr_gtm/blocks/aero.py:17-40
source_kind: 源码
verification: verified
---

## 事实陈述

Aero 块从打包的 `aero_tables.npz` 读取基础气动、作动面、动态导数与雷诺数表，系数顺序统一为 `[CX, CY, CZ, Cl, Cm, Cn]`。为复现 gtm_ad 的 MATLAB 约定，雷诺数表按 Fortran 列主序展平后在 (altitude_ft, mach) 规则网格上重建，角速率项用 Kalviste 分解。气动力/力矩在块内按参考几何与力臂折算成 FRD 载荷，块外看不到表结构与方向约定。
