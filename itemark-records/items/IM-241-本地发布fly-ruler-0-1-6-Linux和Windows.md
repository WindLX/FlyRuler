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

复用IM-240完整pre-commit与版本检查；Linux最终manylinux2.28 wheel完成隔离和基线验收；Windows最终wheel交叉构建及已完成库存/Twine检查保留，按用户后续明确指示不执行Windows验收。提交main与v0.1.6精确推送且不触发Actions；PyPI/GitHub Release各只有Linux/Windows wheel和sdist三项，公开PyPI干净安装核对。

## 当前下一步

添加v0.1.6标签Actions排除与skip-ci提交，检查版本不存在后构建两平台最终产物；复用现有manylinux镜像、Windows交叉工具链和专用Windows VM执行验收，随后上传并公开安装核对。

## 进展

- 2026-11-02：0.1.6版本/发行说明以d4e0aa6提交并推送main，v0.1.6标签已加入Actions排除，提交带skip-ci且查询无新工作流。修复Windows VM源码快照缺build_backend.py（窄测试4项通过）以0ac713d推送。Linux manylinux2.28和Windows x86_64最终wheel已构建；Linux release profile完整验收和GLIBC<=2.28检查通过。旧Windows专用VM存储缺失，现正重建验证环境，尚未打tag或上传。
- 2026-11-02：用户明确要求“不用做windows验收”。已停止本任务的Windows VM/ISO下载，不再运行Windows宿主验收；保留已构建Windows wheel并按用户接受的范围发布。已完成的跨平台包库存/Twine检查保留，发布说明明确Windows交叉构建但无本轮Windows宿主运行证据。Linux完整release profile、GLIBC2.28检查及glibc2.28容器烟测继续保留。
