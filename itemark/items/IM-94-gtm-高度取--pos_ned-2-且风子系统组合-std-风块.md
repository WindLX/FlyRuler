---
id: IM-94
kind: fact
group: gtm
title: gtm 高度取 -pos_ned[2] 且风子系统组合 std 风块
source: models/fr_gtm/src/fr_gtm/system.py:78-84
source_kind: 源码
verification: verified
---

## 事实陈述

系统的「高度」约定为正的 `-pos_ned[2]`，由 Root 计算后同时驱动风切变与大气。Dryden 的 airspeed 取机体速度模长而非风修正 TAS，以避免 wind↔aero 代数环。风子系统由 std 的 WindShear/SteadyWind/DrydenTurbulence 组合，外面加一层 GTM 运行时参数 `wind_speed/wind_direction/turbulence_level`，方向全程用弧度。湍流参数低于阈值时 gust 与 omega 归零，但保留标准 Dryden 状态布局。
