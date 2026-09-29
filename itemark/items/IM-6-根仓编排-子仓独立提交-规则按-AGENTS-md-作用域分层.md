---
id: IM-6
kind: fact
group: workspace
title: 根仓编排、子仓独立提交，规则按 AGENTS.md 作用域分层
source: AGENTS.md:3; AGENTS.md:7-12
source_kind: 配置
verification: verified
---

## 事实陈述

FlyRuler 是多仓工作区：根仓以 Git 子模块管理 `packages/`、`models/`、`toolkit/`、`fly_ruler_docs`，自身只负责编排与跨仓规则，业务实现和提交都在对应子仓完成。规则按作用域分层：根 `AGENTS.md` 只写跨仓约定与索引，各子仓根部的 `AGENTS.md` 只补充本仓独有事实与边界、不得重复上级条目；根 `justfile` 的分组 recipe 只是把各子仓自己的 `just` 入口串起来。
