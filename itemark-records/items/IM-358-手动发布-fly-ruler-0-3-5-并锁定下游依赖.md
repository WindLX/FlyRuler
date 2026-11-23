---
id: IM-358
kind: work
group: workspace
title: 手动发布 fly-ruler 0.3.5 并锁定下游依赖
status: in_progress
completion_note: ''
completion_evidence: ''
---

## 目标

从 IM-357 的提交手动发行 fly-ruler 0.3.5，同步工作区及独立消费者。

## 验收

通过根 pre-commit，在 Linux 和 Windows wheel 与 sdist 验收后上传 GitHub 和 PyPI；用公开包验证安装、下游锁和运行。Windows 不做虚拟机核验。

## 当前下一步

版本与依赖更新，运行全工作区门禁。
