---
id: IM-33
kind: work
group: plot
title: 修复 plot 工作区面板状态的取值分支错误
status: done
completion_note: 删除无实际功能的遗留停靠字段，三个面板穷举分派，旧快照多余字段不会覆盖对比篮开关。
completion_evidence: Plot just check通过，just test为Vitest7通过+Deno24通过；just build实际构建前端与干净staging工具通过。新增uiStore5项回归覆盖独立切换、恢复默认值及旧快照。
parent: IM-32
---

## 目标

删除无UI、持久化或服务端实际用途的basketDockExpanded遗留类型字段和setter取值，现有三个面板穷举分派，不新增停靠功能。

## 验收

三个面板分别更新且互不影响；工作区偏好恢复和默认值通过回归；Plot just check/test/build通过；旧快照中额外字段不影响恢复。

## 当前下一步

实现已结账，最终统一wheel验收继续覆盖包含新前端的Plot。

## 来源明细

- 来自 IM-20 的 plot 页面撰写子代理在逐行核对源码时的发现（2026-10-01）：`packages/fly_ruler/plot/src/stores/uiStore.ts` 的 `setPanelState` 把 `basketDockExpanded` 落到 `basketOpen` 分支。
- 同批发现已修复的条目见 IM-32；本条不在 IM-32 的来源清单内，故单独立项。
