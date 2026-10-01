---
id: IM-7
kind: work
group: workspace
title: 导入历史并统一源码与开发环境
status: in_progress
completion_note: ''
completion_evidence: ''
parent: IM-1
depends_on:
- IM-2
---

## 目标

十仓完整历史导入主仓，建立packages/fly_ruler单发行源码，统一根uv workspace、入口、下游依赖和必要模板路径。

## 验收

四个子模块保留；Python导入不改名；用户数据和历史保留；默认四件套可用且不依赖SDK初始化。

## 当前下一步

保存当前 Git 数据与十仓完整目录，取消对应 gitlink 后进行 subtree 历史导入和逐文件比较。

## 进展

2026-10-01：按用户确认的实施方案建立事项；尚未完成验收。

## 历史进展
