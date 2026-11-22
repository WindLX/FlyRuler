---
id: IM-356
kind: work
group: workspace
title: 准备并交付 fly-ruler 0.3.4 与下游锁文件
status: done
completion_note: v0.3.4 已按子仓、主仓、标签顺序推送，本地手动发布三份产物到 GitHub 与 PyPI。五个下游均已锁定、安装、运行行为验证并提交推送，主仓更新四个 gitlink；FLEXOP 独立管理。
completion_evidence: https://github.com/WindLX/FlyRuler/releases/tag/v0.3.4；https://pypi.org/project/fly-ruler/0.3.4/；tag 1d040612；results/release-0.3.4 下的 linux-final/evidence.json、manylinux/evidence.json、win-pe.log、sdist-basic.log、sdist-test.log、pypi-basic.log 与各下游 *-install.log。
---

## 目标

准备 fly-ruler 0.3.4 本地发布候选，统一工作区与独立消费仓声明；公开交付与发布后锁定作为后续阶段。

## 验收

版本入口一致、工作区 pre-commit 通过，各仓分批提交。发布获授权后，先推送子仓以保证 gitlink 可取，再按发布流程构建和验收正式附件。PyPI 可安装后，从注册表生成 quad、F-16、GTM、FLEXOP 和 ROS 2 的 uv.lock，检查锁定版本并验证安装；更新主仓子模块指针。

## 当前下一步

本次发布与下游迁移均已完成。

## 进展

主仓候选 01095b54；下游 quad 056b7b9、F16 a613667、GTM 9b58255、FLEXOP 2b9bb1f、ROS 2 6153764；eVTOL 与模型模板在主仓。普通、JAX 和 CUDA extras 按各项目已有的下限或精确锁定策略更新。PyPI 版本端点返回 404，独立锁不改来源。
版本一致性通过。根 pre-commit 首跑在 Graph 样例清单越界路径处停止；已修复样例与使用者，Graph 10 项浏览器测试通过；已续跑 Plot、test-docs、test-ci，全部通过。前序 Rust 233 项、core/std/docs 2440 项、发行验收 50 项通过；教学示例 66 通过、3 跳过。0.3.4 离线站点已暂存到阅读包。
五个独立仓先推送，随后推送主仓及 v0.3.4（1d040612）。发布流程排除该 tag，分支提交使用 [skip ci]。Linux 最终 wheel ELF 的最高 GLIBC 为 2.28，Windows 已检查 AMD64 PE32+ 和归档；sdist 从源码重建并运行验收。初次 wheel 验收访问 IM-347 已撤销的旧版页面，已将外部验收器改为当前入口并重新检查同一批文件；未修改产物或移动标签。
Linux wheel / sdist 已通过 NumPy、CasADi、JAX 数值轨迹、native 与 C++ 验收。PyPI 独立安装后完成十步模型与 Graph/Plot/fr-docs 服务验证。模型仓通过旋翼、LEF 平衡、发动机阶跃和执行器积分边界测试；ROS 2 通过真实工程生成。提交：quad 8591167、F16 d05a7d3、GTM 56380f4、FLEXOP 9894429、ROS 2 aab52da。
