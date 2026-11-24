---
id: IM-361
kind: work
group: workspace
title: 手动发布 fly-ruler 0.3.6 并更新下游依赖
status: in_progress
completion_note: ''
completion_evidence: ''
---

## 目标

把 [[IM-359]] 和 [[IM-360]] 的可核成果纳入 fly-ruler 0.3.6 手动发行，并更新正式下游依赖。

## 验收

- 根 pre-commit 和版本一致性校验通过。
- Linux x86_64 manylinux 2.28 wheel、Windows AMD64 wheel 和 sdist 经本地构建和验收后上传到 PyPI 与 GitHub。Windows 仅校验归档和 PE。
- 独立环境从 PyPI 安装；eVTOL、quad、F16、GTM、FLEXOP、ROS 2 和已登记的 GTM 控制下游同步依赖；上游与独立下游的本轮提交保持可复现。
