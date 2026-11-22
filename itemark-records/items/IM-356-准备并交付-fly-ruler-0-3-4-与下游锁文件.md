---
id: IM-356
kind: work
group: workspace
title: 准备并交付 fly-ruler 0.3.4 与下游锁文件
status: in_progress
completion_note: ''
completion_evidence: ''
---

## 目标

准备 fly-ruler 0.3.4 本地发布候选，统一工作区与独立消费仓声明；公开交付与发布后锁定作为后续阶段。

## 验收

版本入口一致、工作区 pre-commit 通过，各仓分批提交。发布获授权后，先推送子仓以保证 gitlink 可取，再按发布流程构建和验收正式附件。PyPI 可安装后，从注册表生成 quad、F-16、GTM、FLEXOP 和 ROS 2 的 uv.lock，检查锁定版本并验证安装；更新主仓子模块指针。

## 当前下一步

本地准备完成。获授权后推送子仓和主仓并构建、验收、发布；PyPI 上线后刷新五个独立仓的锁文件，验证公开安装并提交 gitlink。

## 进展

主仓候选 01095b54；下游 quad 056b7b9、F16 a613667、GTM 9b58255、FLEXOP 2b9bb1f、ROS 2 6153764；eVTOL 与模型模板在主仓。普通、JAX 和 CUDA extras 按各项目已有的下限或精确锁定策略更新。PyPI 版本端点返回 404，独立锁不改来源。
版本一致性通过。根 pre-commit 首跑在 Graph 样例清单越界路径处停止；已修复样例与使用者，Graph 10 项浏览器测试通过；已续跑 Plot、test-docs、test-ci，全部通过。前序 Rust 233 项、core/std/docs 2440 项、发行验收 50 项通过；教学示例 66 通过、3 跳过。0.3.4 离线站点已暂存到阅读包。
