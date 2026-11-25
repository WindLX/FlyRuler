---
id: IM-364
kind: work
group: workspace
title: 手动发布 fly-ruler 0.3.7 并更新下游依赖
status: done
completion_note: fly-ruler 0.3.7 手动发布至 PyPI 和 GitHub；独立下游已安装正式 0.3.7、更新锁并推送，主仓同步 gitlink。gtm_fep 仅改本地约束和锁。
completion_evidence: 发布提交 1982bb23；https://pypi.org/project/fly-ruler/0.3.7/；https://github.com/WindLX/FlyRuler/releases/tag/v0.3.7；results/release-0.3.7/ 中 precommit.log、linux-final/evidence.json、windows-pe.log、sdist-acceptance.log、pypi-basic-verified.log、下游安装和推送日志。
---

## 目标

把 [[IM-362]]、[[IM-363]] 和 [[IM-360]] 纳入 0.3.7，手动发布到 PyPI 与 GitHub，更新下游 fly-ruler 依赖。参照 [[IM-361]]，不启动发布 Actions。

## 验收

根 pre-commit 与版本门禁通过；Linux x86_64 manylinux 2.28 wheel、Windows AMD64 wheel 及 sdist 本地构建。Linux 验证隔离安装运行和 glibc；Windows 只检查归档与 PE，不跑虚拟机。上传后从公开 PyPI 安装与验证下游。

## 当前下一步

无。

## 验收结果

根 pre-commit 通过（Python core/std/docs 2470 项、Rust 233 项；其后发行工具、示例、模型、前端、文档与 CI 范围检查均通过），根版本门禁通过。Linux wheel 的 GLIBC 上限为 2.28；wheel 和 sdist 隔离安装验证 NumPy/CasADi/JAX、native、C++。Windows AMD64 wheel 归档和 PE32+ 通过，按要求未跑 VM。PyPI 和 GitHub 各有两套 wheel 和一份 sdist；从公开 PyPI 重新安装通过十步模型和 Docs/Graph/Plot。下游提交：quad ce378e3、F16 e99f405、GTM 82ee1ff、FLEXOP 7e3819d、ROS 2 e745ef4，均已推送并通过聚焦安装回归；eVTOL 约束在发布提交更新。gtm_fep 锁验证通过，其余包版本不变。
