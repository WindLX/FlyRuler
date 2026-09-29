---
id: IM-93
kind: fact
group: gtm
title: gtm 的尺度与 flap/gear 构型由 GTMConfig.default 统一派生
source: models/fr_gtm/src/fr_gtm/config.py:396-465
source_kind: 源码
verification: verified
---

## 事实陈述

GTM 的 `is_fullscale` 与 `Mode`（normal、0.5_flap_gear_up、1_flap_gear_up、1_flap_gear_down）是顶层构型选择，`GTMConfig.default()` 由它们统一派生气动几何、发动机、作动器、传感器、地面前置与气动表增量。几何、发动机、作动器、传感器与气动资源因此被 fullscale/mode 选择耦合在一起，flap/gear 增量在 aero 块内以系数增量施加而不改变语义端口。约定要求切换尺度或 flap/gear 时必须走 `default()`，不能各自独立构造嵌套 config。
