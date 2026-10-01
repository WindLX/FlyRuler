---
id: IM-10
kind: work
group: workspace
title: 验收Linux统一发行包与四件套
status: in_progress
completion_note: ''
completion_evidence: ''
parent: IM-1
---

## 目标

构建 fly-ruler Linux x86_64 完整非 editable wheel，在 glibc 2.28 和全新 CPython 3.12/3.13/3.14 环境验证四件套。

## 验收

pip/uv 隔离安装；类型、模板、原生能力、三后端轨迹、Recorder/Loader 往返、Graph 模型和 Plot 真实 Parquet；只读安装目录运行；默认不依赖 SDK 子模块。

## 当前下一步

历史清理完成；待 IM-13 最终检查收敛，构建非 editable manylinux_2_28 wheel 并启动隔离安装验收。

## 进展

2026-10-01：按用户确认的实施方案建立事项；尚未完成验收。
- 2026-10-01：按用户新指令完成历史过滤与快照树清理，误提交target的1562个追踪路径已彻底退出主仓可达历史，保留本机目录；git fsck通过，对象库504MiB降到42.13MiB。完整备份在仓库外 FlyRuler-history-backup-before-target-removal-20261001。

## 历史进展
