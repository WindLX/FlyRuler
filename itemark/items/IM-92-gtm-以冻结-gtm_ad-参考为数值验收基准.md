---
id: IM-92
kind: fact
group: gtm
title: gtm 以冻结 gtm_ad 参考为数值验收基准
source: models/fr_gtm/README.md:136-147
source_kind: 源码
verification: verified
---

## 事实陈述

fr_gtm 的数值行为以外部 `gtm_ad` 实现的冻结结果为准：`tests/data/gtm_reference.npz` 覆盖两个尺度、四种 flap/gear 构型、高/低 Dryden 湍流、不确定性与传感器噪声，另有一份更小的 backend trajectory reference 守护跨后端回归。参考由 `scripts/generate_reference.py` 在带 `gtm_ad` 的环境里显式重生成，常规测试只读 npz、不依赖外部 checkout。气动数据同样以包资源 `aero_tables.npz` 打包，禁止运行时加载 MATLAB/Scipy 数据。
