---
id: IM-101
kind: work
group: px4
title: 修正 px4 AGENTS.md 的目录（core/、bindings/python/、cli/）
status: todo
completion_note: ''
completion_evidence: ''
---

## 目标

`packages/fly_ruler_px4/AGENTS.md:9` 把事实源写成 `rust/`、`python/`，但子仓实际布局是 `core/` + `bindings/python/` + `cli/`。该不一致源于工作树中未提交的纯 Python→Rust 迁移。待迁移提交时同步修正 AGENTS.md 的目录说明，使入口描述与实际布局一致。

## 验收

- `packages/fly_ruler_px4/AGENTS.md:9` 列出的目录与子仓实际布局一致。
- AGENTS.md 其余章节（命令入口、边界）与迁移后的实现仍然相符。

## 当前下一步

确认工作树中的 Python→Rust 迁移提交后，按 `core/`、`bindings/python/`、`cli/` 重写该行。
