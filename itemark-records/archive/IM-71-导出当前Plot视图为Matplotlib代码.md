---
id: IM-71
kind: work
group: plot
title: 导出当前Plot视图为Matplotlib代码
status: done
completion_note: 生成可编辑Matplotlib与共享配置，完整读取原始Parquet并复现样式、布局、轴范围及三种时间锚点。
completion_evidence: packages/fly_ruler/plot/server/export.ts；tests/python/test_export.py；5000点实际Python执行与图像输出通过。
parent: IM-54
depends_on:
- IM-70
---

## 目标

生成读取原始Parquet的可编辑Python代码。

## 验收

完整点数；相对引用；布局样式图例轴范围及时间变换一致。

## 当前下一步

本子项已完成，证据见完成说明与进展；后续按依赖前沿接续。

## 进展

2026-10-03：用户授权实施，创建可独立验收子项。
- 2026-10-03：生成可编辑Matplotlib与共享配置，完整读取原始Parquet并复现样式、布局、轴范围及三种时间锚点。 实际验证：packages/fly_ruler/plot/server/export.ts；tests/python/test_export.py；5000点实际Python执行与图像输出通过。
