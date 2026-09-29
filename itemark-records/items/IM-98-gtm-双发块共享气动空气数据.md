---
id: IM-98
kind: fact
group: gtm
title: gtm 双发块共享气动空气数据
source: models/fr_gtm/src/fr_gtm/blocks/engine.py:21-104
source_kind: 源码
verification: verified
---

## 事实陈述

Engine 块用 4 号作动器通道的油门、机体角速率以及 Aero 块产出的 `pressure_ratio`/`qbar` 计算双发推力、ram drag、安装位置力矩与陀螺力矩。推力与参考转速用最高次在前的多项式求值，左右发动机共享同一组多项式系数，但有独立的安装角与位置向量。发动机因此与 Aero 通过空气数据端口耦合，而不是各自重复大气计算。
