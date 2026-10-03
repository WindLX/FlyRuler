---
id: IM-68
kind: work
group: plot
title: 实现Plot递归发现与刷新一致性
status: done
completion_note: 递归Parquet/metadata监听、目录变更重扫、来源修订失效与过期响应拒绝已交付。
completion_evidence: packages/fly_ruler/plot/server/watch.ts；tests/server/view_test.ts；src/stores/plotRegression.test.ts；21 Deno与10 Vitest通过。
parent: IM-54
depends_on:
- IM-66
---

## 目标

递归监听Parquet和metadata，刷新对应曲线并消除过期响应。

## 验收

新增/变化/删除明确反馈；相关缓存失效；新增不重跑脚本。

## 当前下一步

本子项已完成，证据见完成说明与进展；后续按依赖前沿接续。

## 进展

2026-10-03：用户授权实施，创建可独立验收子项。
- 2026-10-03：递归Parquet/metadata监听、目录变更重扫、来源修订失效与过期响应拒绝已交付。 实际验证：packages/fly_ruler/plot/server/watch.ts；tests/server/view_test.ts；src/stores/plotRegression.test.ts；21 Deno与10 Vitest通过。
