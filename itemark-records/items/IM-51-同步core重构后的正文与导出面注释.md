---
id: IM-51
kind: work
group: docs
title: 同步core重构后的正文与导出面注释
status: done
completion_note: 当前core正文、源码公开docstring与说明性注释已按新构造、目标、运行/批量描述、产物恢复保存契约校准；补齐54项API缺口，自动参考统一生成。IM-28/29深度重写另行推进。
completion_evidence: build/reports/release-readiness/project-evidence.json；docs/src/fly_ruler_docs/reference；API缺口0、docstring风格问题0，513条摘要提示不阻断；16项工具回归、167页链接、94页正文、14页图示、2份片段脚本及漂移通过。根构造异常按Rust源码和17项声明回归核实。
parent: IM-46
depends_on:
- IM-46
---

## 目标

由本轮协调者及gpt-6-luna接手现有core正文、公开入口说明及docstring准确性收尾；补真实API缺口，同步重构后的调用与产物布局，不启动IM-28/29整套深度重写。

## 验收

更新显式 .build/config 关联、fr.targets 与 Compiler 的 compile/convert/export/save/load/inspect、DM/SX/MX/独立批量模型、精简运行包及源码工程布局；文档 build、链接、API 漂移与 docstring 门禁通过。

## 当前下一步

本轮准确性收尾已完成；各组件文档用户审阅保留在IM-18～21，整套渐进教程/架构深写留在IM-28/29。

## 证据

build/reports/release-readiness/project-evidence.json；docs/src/fly_ruler_docs/reference；API缺口0、docstring风格问题0，513条摘要提示不阻断；16项工具回归、167页链接、94页正文、14页图示、2份片段脚本及漂移通过。根构造异常按Rust源码和17项声明回归核实。

## 进展

- 2026-10-02：当前core正文、源码公开docstring与说明性注释已按新构造、目标、运行/批量描述、产物恢复保存契约校准；补齐54项API缺口，自动参考统一生成。IM-28/29深度重写另行推进。
