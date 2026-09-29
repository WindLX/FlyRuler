---
id: IM-102
kind: work
group: stick
title: 修正 stick AGENTS.md 的目录（src/ 与 src/fly_stick/）
status: todo
completion_note: ''
completion_evidence: ''
---

## 目标

`packages/fly_stick/AGENTS.md:9` 把事实源写成 `rust/`、`python/`，但子仓实际布局是 `src/`（Rust crate 与 `src/fly_stick/` Python 封装）。修正该行，使入口描述与实际布局一致。

## 验收

- `packages/fly_stick/AGENTS.md:9` 列出的目录与子仓实际布局一致。
- stick 子仓的检查与测试保持通过。

## 当前下一步

把该行改为 `src/`（Rust crate 与 `src/fly_stick/` 用户封装）。
