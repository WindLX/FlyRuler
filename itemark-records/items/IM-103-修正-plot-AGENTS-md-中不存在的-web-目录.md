---
id: IM-103
kind: work
group: plot
title: 修正 plot AGENTS.md 中不存在的 web/ 目录
status: todo
completion_note: ''
completion_evidence: ''
---

## 目标

`toolkit/fly_ruler_plot/AGENTS.md:9` 把事实源写成 `src/`、`web/`，但子仓没有 `web/` 目录：前端代码位于 `src/` 与根目录的 `index.html` / `vite.config.ts`。修正该行，避免后来者按不存在的目录结构找代码。

## 验收

- `toolkit/fly_ruler_plot/AGENTS.md:9` 列出的目录在子仓中真实存在。
- 该行的描述能区分查询/HTTP 层与前端界面所在位置。

## 当前下一步

核对子仓实际目录后改写该行。
