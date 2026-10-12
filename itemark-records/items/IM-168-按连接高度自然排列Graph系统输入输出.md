---
id: IM-168
kind: work
group: graph
title: 按连接高度自然排列Graph系统输入输出
status: done
completion_note: 系统输入输出按所连端口中位高度自然排列，PAV 分开重叠节点；测量尺寸、直通与多连接顺序均有回归。
completion_evidence: packages/fly_ruler/graph/src/composables/useAutoLayout.ts；packages/fly_ruler/graph/tests/frontend/auto_layout_test.ts（9 项通过）；packages/fly_ruler/graph/tests/browser/descriptions.spec.ts（布局浏览器回归通过）；docs/dev/components/graph.md
---

## 目标

保留系统输入/输出位于语义图两侧，纵向位置追随实际连接端口，仅在节点重叠时让位，允许自然的不等间距。

## 验收

不同高度分支的系统输入输出对齐端口；密集端口满足测量高度与最小间距；直通输入输出正确布局；端口排序不依赖多连接的最后一条边；布局与浏览器回归通过。

## 当前下一步

布局、回归和文档已完成，随工作区门禁统一提交。

## 进展

- 2026-10-12：系统端口按所连 handle 中位高度排列，PAV 仅分开冲突节点；布局和真实浏览器分支核验通过。多连接排序改用中位数，并固定 dagre 边插入顺序，消除连接数组顺序造成的布局变化。

## 历史进展
