---
id: IM-12
kind: work
group: workspace
title: 准备发行元数据与五平台构建验收CI
status: todo
completion_note: ''
completion_evidence: ''
depends_on:
- IM-10
---

## 目标

补齐自有发行代码 MIT 许可（2026 windlx）、第三方许可及发行元数据；准备 Linux x64/arm64、macOS x64/arm64、Windows x64 原生构建验收 CI。

## 验收

Linux x64本地实测；其余平台CI配置与脚本交付并标明未实测。Linux基线manylinux_2_28，macOS deployment target15.0。CI只构建验收保存产物，不上传、不推送、不配置发布账号。

## 当前下一步

完善各平台工具与原生依赖闭包；完成最终 Linux wheel 后整合 CI。

## 进展

2026-10-01：按用户确认的实施方案建立事项；尚未完成验收。

## 历史进展
