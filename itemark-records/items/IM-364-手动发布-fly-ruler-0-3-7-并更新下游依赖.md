---
id: IM-364
kind: work
group: workspace
title: 手动发布 fly-ruler 0.3.7 并更新下游依赖
status: in_progress
completion_note: ''
completion_evidence: ''
---

## 目标

把 [[IM-362]]、[[IM-363]] 和 [[IM-360]] 纳入 0.3.7，手动发布到 PyPI 与 GitHub，更新下游 fly-ruler 依赖。参照 [[IM-361]]，不启动发布 Actions。

## 验收

根 pre-commit 与版本门禁通过；Linux x86_64 manylinux 2.28 wheel、Windows AMD64 wheel 及 sdist 本地构建。Linux 验证隔离安装运行和 glibc；Windows 只检查归档与 PE，不跑虚拟机。上传后从公开 PyPI 安装与验证下游。

## 当前下一步

根门禁与发行构建；门禁通过才向 GitHub 和 PyPI 发版。
