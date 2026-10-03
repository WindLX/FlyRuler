---
id: IM-72
kind: work
group: plot
title: 实现携带数据的Plot搬迁导出
status: done
completion_note: 携带所用完整Parquet、保留相对目录并去重；搬迁与删除原始数据后仍可出图。
completion_evidence: packages/fly_ruler/plot/tests/python/test_export.py；搬迁原目录后5000点和PNG输出验证通过。
parent: IM-54
depends_on:
- IM-71
---

## 目标

导出代码依赖说明与去重原始数据，保留相对目录。

## 验收

搬迁后不依赖原始目录可运行；数据不裁剪。

## 当前下一步

本子项已完成，证据见完成说明与进展；后续按依赖前沿接续。

## 进展

2026-10-03：用户授权实施，创建可独立验收子项。
- 2026-10-03：携带所用完整Parquet、保留相对目录并去重；搬迁与删除原始数据后仍可出图。 实际验证：packages/fly_ruler/plot/tests/python/test_export.py；搬迁原目录后5000点和PNG输出验证通过。
