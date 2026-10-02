---
id: IM-7
kind: work
group: workspace
title: 导入历史并统一源码与开发环境
status: done
completion_note: 完整历史、布局、共享环境、依赖、构建入口、文档归档与迁移必需脚手架修订已验收。
completion_evidence: 十仓原文件逐项一致与历史可达；根check-packages/check-models/check-toolkit/check-docs通过；无四SDK目录的默认安装及两个CLI通过；临时scaffold回归通过。
parent: IM-1
depends_on:
- IM-2
---

## 目标

十仓完整历史导入主仓，建立packages/fly_ruler单发行源码，统一根uv workspace、入口、下游依赖和必要模板路径。

## 验收

四个子模块保留；Python导入不改名；用户数据和历史保留；默认四件套可用且不依赖SDK初始化。

## 当前下一步

已转入IM-8用户样板审阅；全面重写和最终发行验收仍由IM-9/10追踪。

## 进展

2026-10-01：按用户确认的实施方案建立事项；尚未完成验收。
- 2026-10-01：十仓以非 squash subtree 导入，原文件逐项比对一致，历史可达；源码、主锁文件、路径和独立SDK边界完成。根四组检查通过，无SDK临时工作区默认安装与两CLI通过；gpt-6-luna完成基线及迁移窄回归。
- 2026-10-01：迁移后的 model scaffold 在临时新 workspace 中实测 setup/check/test（4项）/inspect通过；模板 source 改为 workspace=true，并提示显式登记新模型与更新主锁。两份skill一致，CLAUDE生成已移除。
- 2026-10-01：统一包justfile已按六类中文命令整理，显式使用主共享环境，运行不隐式同步；依赖下限抬至本轮已验证版本。工具自解压缓存移出wheel scripts，帮助验证在临时目录进行，默认安装检查通过。

## 历史进展
