---
id: IM-29
kind: fact
group: f16
title: 地面接触是可选的 std 子系统，默认关闭保拓扑兼容
source: models/fr_f16/src/fr_f16/config.py:284
source_kind: 源码
verification: verified
---

## 事实陈述

地面接触只有在 `F16Config.default(enable_ground=True)` 时才作为共享 std `GroundContact` 子系统挂载，机轮/支柱位置取自 JSBSim F-16A 数据并在 `_build_ground_config` 集中转成 FRD/SI。启用后接触力并入 eom 受力与加速度计比力，并额外导出每轮的 penetration 与法向/纵向/侧向载荷。默认禁用是为了保持与 pyf16 兼容的拓扑和向量布局。
