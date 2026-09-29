---
id: IM-97
kind: fact
group: gtm
title: gtm 地面接触默认关闭以保持参考拓扑
source: models/fr_gtm/README.md:127
source_kind: 源码
verification: verified
---

## 事实陈述

地面接触是可选的共享 std `GroundContact` 子系统，只有当 `GTMConfig.default(enable_ground=True)` 时才挂载，使用 NASA GTM T2 的前轮/左右主轮位置。启用后接触力并入刚体受力、加速度计比力与 `nz`，并额外导出每轮 penetration 与法向/纵向/侧向载荷。默认禁用是为了保持参考的 25 状态拓扑与参数布局，启用只增加 `ground_down` 参数与地面诊断输出。
