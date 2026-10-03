---
id: IM-66
kind: work
group: plot
title: 统一Plot轨迹与视图契约
status: done
completion_note: 已统一相对路径轨迹标识和PlotView，贯通查询、GUI、新快照；旧快照保持原文件。
completion_evidence: packages/fly_ruler/plot/src/types/view.ts；packages/fly_ruler/plot/tests/server/view_test.ts；packages/fly_ruler/plot/tests/server/workspace_test.ts；最终Plot check/test/build/test-binary通过（10 Vitest、21 Deno、1 Python、1 binary）。
parent: IM-54
---

## 目标

相对Parquet路径与batch贯通查询、图表和新快照。

## 验收

同名文件可区分；共享PlotView；旧快照提示不兼容且不覆盖。

## 当前下一步

本子项已完成；后续沿依赖前沿推进IM-67、IM-68、IM-69。

## 进展

2026-10-03：用户授权实施，创建可独立验收子项。
- 2026-10-03：实现与验证已完成；共享PlotView及相对路径查询/快照回归通过。
