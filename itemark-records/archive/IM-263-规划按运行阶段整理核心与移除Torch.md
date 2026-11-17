---
id: IM-263
kind: work
group: core
title: 规划按运行阶段整理核心与移除Torch
status: done
completion_note: 只读梳理当前pipeline与4个deepening候选，给出Torch撤回完整范围、阶段owner、推荐顺序与行为验收。可视化HTML在临时目录生成并打开，未实施业务变更；等待用户选择下一步深入方向。
completion_evidence: /tmp/architecture-review-20261111-143659.html；两独立explorer基于当前源码/最近规则/术语/ADR只读盘点；Chromium实际渲染1个Mermaid图、4张before/after候选、27个有效文件链接，1440与760宽度无整页横向溢出，截图已目视检查。
---

## 目标

对当前worktree作只读架构梳理，解释声明、准备、生成、保存/恢复、执行及工程导出的真实pipeline；规划按阶段收敛职责、减少类/函数与跨module往返，并列清Torch完整撤回范围。本轮只评估和规划，不移动/删除实现，不启动新的实施goal。

## 验收

- 给出用户流程与实际内部调用的区别，明确每阶段输入、产物、资源owner及分支。
- 架构候选具具体源码证据、before/after可视化、deletion test、locality/leverage收益及推荐顺序，不以文件数量替代判断。
- Torch撤回覆盖专属文件、共享生成/恢复/类型分支、依赖/工具/文档，保留native batch/JAX向量化与非Torch数值能力。
- HTML报告生成在系统临时目录并打开/检查实际渲染；记录当前阶段与后续选择，不实施业务修改。

## 当前下一步

用户已选择A/B/C/D全部深入设计，正式方案见docs/dev/components/core/17-stage-pipeline-design.md；后续实施统一由[[IM-264]]及[[IM-265]]至[[IM-270]]追踪，等待独立实施授权。当前支持事实不提前改写，不退役Torch术语或删源码。

## 进展

当前发现：core根17个.py文件，runtime/model.py829行/12类；主要问题是生成先建runtime再save、运行属性反向物化、模型事实寄居runtime和发布规则散落。Torch影响core25源文件（含6模板）、std4文件，专属8文件2080行可整块删除，37手写文档需同步；保留native batch/JAX vmap与非Torch导数能力，不按nvidia前缀清锁。报告已区分用户流程与当前implementation，不仅按文件数量重排。
- 2026-11-11：A/B/C/D详细设计已交付：阶段interface、字段与资产所有权、产物事务、生成/绑定分离、逐文件归属、删除清单及下游行为验收均进入正式设计17；新实施父项IM-264与子项IM-265至IM-270均为todo，不重开已完成评估。

## 历史进展
