---
id: IM-241
kind: work
group: workspace
title: 本地发布fly-ruler 0.1.6 Linux和Windows
status: in_progress
completion_note: ''
completion_evidence: ''
---

## 目标

按用户授权提交并推送0.1.6版本/发行说明，因Actions额度不足改用本地门禁正式发布，仅Linux x86_64、Windows x86_64 wheel及sdist；不发布macOS/arm64或独立Graph/Plot工具。保留ROS2现有修改，不使用subagent。

## 验收

复用IM-240的完整pre-commit与版本检查；构建当前manylinux2.28和Windows最终wheel并验收真实数据、包内Graph/Plot网页、数值/native能力。精确提交、main和v0.1.6推送，禁止启动Actions；PyPI与GitHub Release仅3项产物，公开索引干净安装验证通过。

## 当前下一步

添加v0.1.6标签Actions排除与skip-ci提交，检查版本不存在后构建两平台最终产物；复用现有manylinux镜像、Windows交叉工具链和专用Windows VM执行验收，随后上传并公开安装核对。
