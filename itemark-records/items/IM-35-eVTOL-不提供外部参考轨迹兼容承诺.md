---
id: IM-35
kind: fact
group: evtol
title: eVTOL 不提供外部参考轨迹兼容承诺
source: fly_ruler_docs/docs/guide/models/fr-evtol.md:5
source_kind: 源码
verification: verified
---

## 事实陈述

`fr_evtol` 被声明为实验性模型，不提供外部参考轨迹兼容承诺，接口、参数布局与数值行为仍可能变化。文档要求不要把它当作稳定基准、飞行验证模型或发布接口；需要稳定工作流时应改用 fr_quad、fr_gtm 或 fr_f16。
