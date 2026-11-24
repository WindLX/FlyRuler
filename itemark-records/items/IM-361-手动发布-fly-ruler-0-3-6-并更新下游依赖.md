---
id: IM-361
kind: work
group: workspace
title: 手动发布 fly-ruler 0.3.6 并更新下游依赖
status: done
completion_note: 0.3.6 已手动发布到 PyPI 与 GitHub，根 pre-commit 和产物验收通过。eVTOL、quad、F16、GTM、FLEXOP、ROS 2 已同步；工作区外 gtm_fep 仅更新正式 SDK 约束和锁，保留其并行开发改动。
completion_evidence: https://pypi.org/project/fly-ruler/0.3.6/；https://github.com/WindLX/FlyRuler/releases/tag/v0.3.6；发布提交 8b968ecf。results/release-0.3.6/ 下保留 precommit.log、linux-final/evidence.json、sdist-acceptance-jax.log、win-pe.log、pypi-basic-with-cli.log、ros2-jazzy.log 和各下游安装日志。
---

## 目标

把 [[IM-359]] 和 [[IM-360]] 的可核成果纳入 fly-ruler 0.3.6 手动发行，并更新正式下游依赖。

## 验收

- 根 pre-commit 和版本一致性校验通过。
- Linux x86_64 manylinux 2.28 wheel、Windows AMD64 wheel 和 sdist 经本地构建和验收后上传到 PyPI 与 GitHub。Windows 仅校验归档和 PE。
- 独立环境从 PyPI 安装；eVTOL、quad、F16、GTM、FLEXOP、ROS 2 和已登记的 GTM 控制下游同步依赖；上游与独立下游的本轮提交保持可复现。

## 验收结果

根 pre-commit 通过（Python 核心 2453 项、Rust 233 项）；Linux wheel 与 sdist 重建完成轨迹、NumPy/CasADi/JAX、native 和 C++ 验收；Windows 已通过 AMD64 PE32+ 和归档检查，未运行 Windows。PyPI 干净环境验证 10 步和 Docs/Graph/Plot，Jazzy 用正式 SDK 验证外置资源搬迁及一步运行。下游提交：quad d615f3e、F16 b8937e2、GTM 24c96f6、FLEXOP d0b0185、ROS 2 2466d4e。gtm_fep 用官方 PyPI 0.3.6 锁定且其余依赖不变，没有提交外部仓既有改动。

## 当前下一步

无。
