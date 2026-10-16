---
id: IM-70
kind: work
group: plot
title: 实现Plot时间联动与面板解除
status: done
completion_note: 数值时间轴联动、单面板退出、独立纵轴与可恢复轴范围已交付。
completion_evidence: packages/fly_ruler/plot/src/composables/useChartSync.ts；src/stores/chartStore.ts；src/stores/plotRegression.test.ts；10 Vitest通过。
parent: IM-54
depends_on:
- IM-67
- IM-69
---

## 目标

同步显示时间轴缩放平移游标，单面板退出，纵轴独立。

## 验收

退出不破坏其他联动；数值轴范围与GUI编辑快照恢复。

## 当前下一步

本子项已完成，证据见完成说明与进展；后续按依赖前沿接续。

## 进展

2026-10-03：用户授权实施，创建可独立验收子项。
- 2026-10-03：数值时间轴联动、单面板退出、独立纵轴与可恢复轴范围已交付。 实际验证：packages/fly_ruler/plot/src/composables/useChartSync.ts；src/stores/chartStore.ts；src/stores/plotRegression.test.ts；10 Vitest通过。
