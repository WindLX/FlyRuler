---
id: IM-358
kind: work
group: workspace
title: 手动发布 fly-ruler 0.3.5 并锁定下游依赖
status: done
completion_note: 已手动发布 Linux x86_64 manylinux 2.28、Windows AMD64 wheel 和 sdist；GitHub Release 与 PyPI 均核对三件附件。五个独立下游已提交并推送公开锁；另按授权仅更新工作区外 gtm_fep 的依赖与锁，不纳入其开发修改。
completion_evidence: https://github.com/WindLX/FlyRuler/releases/tag/v0.3.5；https://pypi.org/project/fly-ruler/0.3.5/；IM-357 提交 4d175b67，发行 tag d3fee6a2。results/release-0.3.5 下的 precommit.log、linux-final/evidence.json、manylinux/evidence.json、win-pe.log、sdist-native.log、pypi-basic.log、pypi-effect.log 和 gtm_fep-control.log。
---

## 目标

从 IM-357 的提交手动发行 fly-ruler 0.3.5，同步工作区及独立消费者。

## 验收

通过根 pre-commit，在 Linux 和 Windows wheel 与 sdist 验收后上传 GitHub 和 PyPI；用公开包验证安装、下游锁和运行。Windows 不做虚拟机核验。

## 当前下一步

已完成。

## 验收结果

根 just pre-commit 通过（核心 Python 回归 2453 项通过，Rust 233 项通过）；Linux wheel、sdist 重建验证十步数值轨迹、native 与 C++，Windows 检查 PE32+ AMD64 与包库存，不做虚拟机验收。独立环境从 PyPI 安装，fr-docs、Graph/Plot 及关闭 effect 的行为测试通过；公开版运行 gtm_fep 的 AngularControlLaw，三组 u 的最大绝对差为 0。quad 34fe669、F16 dc0d1de、GTM 80be892、FLEXOP 3327d7d、ROS 2 bc76a0a；五个仓均从各自锁安装并通过定向行为验证。eVTOL 随工作区更新。gtm_fep 的 uv lock --check 通过，除 SDK 及其约束外锁定依赖未变。
