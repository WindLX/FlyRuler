---
id: IM-33
kind: work
group: core
title: 修复 plot 工作区面板状态的取值分支错误
status: todo
completion_note: ''
completion_evidence: ''
parent: IM-32
---

## 目标

修正 `plot` 工作区面板状态的取值分支错误：`packages/fly_ruler/plot/src/stores/uiStore.ts` 的 `setPanelState` 把 `basketDockExpanded` 写进了 `basketOpen` 分支，导致「对比篮」的停靠展开状态与开关状态互相覆盖，界面在特定操作序列后表现与用户预期不一致。

## 验收

- `setPanelState` 按字段名分别落盘 `basketOpen` 与 `basketDockExpanded`，两者互不影响。
- 前端 `pnpm test:unit` 通过；补一条覆盖该分支的 vitest 用例，断言只改其中一个字段时另一个字段不变。
- `packages/fly_ruler/plot` 的 `just check` 与 `just build` 通过。
- 若行为变更会影响工作区快照兼容性，在 `docs/dev/components/plot.md` 的「语义边界」里补一句说明。

## 当前下一步

定位 `src/stores/uiStore.ts` 的 `setPanelState` 分支写法，按字段名分派并补回归用例；随后跑 `just check` 与 `just build` 复核。

## 来源明细

- 来自 IM-20 的 plot 页面撰写子代理在逐行核对源码时的发现（2026-10-01）：`packages/fly_ruler/plot/src/stores/uiStore.ts` 的 `setPanelState` 把 `basketDockExpanded` 落到 `basketOpen` 分支。
- 同批发现已修复的条目见 IM-32；本条不在 IM-32 的来源清单内，故单独立项。
