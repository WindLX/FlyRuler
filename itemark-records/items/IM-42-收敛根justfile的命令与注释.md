---
id: IM-42
kind: work
group: workspace
title: 收敛根justfile的命令与注释
status: todo
completion_note: ''
completion_evidence: ''
parent: IM-1
---

## 目标

参照刚完成的 `docs/justfile` 收敛，把仓库根 `justfile` 也收成「少量可见命令 + 详细注释」，细粒度转发 recipe 转为 `_` 前缀私有。

## 现状

根 `justfile` 目前有 40+ recipe：`check-packages`/`test-packages`/`check-models`/`test-models`/`check-toolkit`/`test-toolkit`/`check-docs`/`test-docs`，以及 `check-core`/`check-std`/`check-rl`/`check-proto`/`check-px4`/`check-stick`/`check-quad`/`check-gtm`/`check-f16`/`check-evtol` 与对应 `test-*`；`check: check-packages check-models check-toolkit check-docs`、`test: test-packages test-models test-toolkit test-docs`、`pre-commit: check test`。命名与注释风格不统一，列表很长。docs 侧已完成同类收敛（IM-41：`docs/justfile` 只留 8 个可见命令）。

## 验收

`just --list` 只列粗粒度命令；`just check`、`just test`、`just pre-commit` 全绿；根 `CONTRIBUTING.md`、`AGENTS.md`、CI 表述同步；不改动各单元内 justfile 的语义。

## 当前下一步

等 `docs/justfile` 收敛落地并交付用户后再进入设计讨论（命名与分组要一次定下来，避免两处风格再次分叉）。
