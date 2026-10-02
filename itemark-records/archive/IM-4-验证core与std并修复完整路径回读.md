---
id: IM-4
kind: work
group: core
title: 验证core与std并修复完整路径回读
status: done
completion_note: 回读路径修复且既有 lowering/native/trim 修改已验收并本地提交。
completion_evidence: 真实 Recorder→Loader 往返、30 项 Loader、trim 路径、三后端混合矩阵、native 冒烟及 Python 检查通过。
parent: IM-2
---

## 目标

审阅既有lowering/native-codegen/trim类型修改；以真实CompiledModel→Recorder→Loader回归修复完整路径读取。

## 验收

旧修改相关验证完成；完整路径、短名及重复局部名字往返回读正确；不改变Parquet格式和状态时序。

## 当前下一步

样板与回读验证已完成，等待IM-8用户审阅。

## 进展

2026-10-01：按用户确认的实施方案建立事项；尚未完成验收。
- 2026-10-01：Recorder→Loader 完整路径回读回归先失败后通过，保留 Parquet 列格式。std Loader 30 项、往返 1 项及 trim 路径、类型和 lint 检查通过；core 混合矩阵三后端及 native 冒烟通过。

## 历史进展
