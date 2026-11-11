---
id: IM-274
kind: work
group: workspace
title: 提交阶段重构并准备fly-ruler 0.2.0发行
status: in_progress
completion_note: ''
completion_evidence: ''
---

## 目标

提交当前主仓与GTM更改，执行pre-commit，准备fly-ruler v0.2.0本地发行提交。按用户追加要求不处理ROS2仓。不推送、不打发布tag、不上传。

## 验收

- 通过唯一版本入口同步0.2.0，刷新锁文件、发行说明并通过版本校验。
- 主仓与GTM更改在实际所属仓提交；ROS2保持原状。
- 执行根pre-commit，修复影响本次候选的真实失败并记录结果。
- GTM当前迁移先提交；正式0.2.0上线后再切换公开发行依赖和独立锁文件。

## 当前下一步

同步发行说明和版本后提交各仓，运行完整门禁与候选包验收。

## 进展

用户授权提交全部更改并准备v0.2.0；发布与推送未授权。GTM发布版依赖切换条件为fly-ruler 0.2.0已正式可安装。
