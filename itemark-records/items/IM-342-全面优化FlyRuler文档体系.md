---
id: IM-342
kind: work
group: docs
title: 全面优化 FlyRuler 文档体系
status: done
completion_note: 参照 Vue 文档范式完成 FlyRuler 全站文档 5 阶段全面优化（首页、快速上手、18 篇深度指南主干、最佳实践、Plot/Graph 实测截图、示例与排障、生态手册与 legacy 清理）。
completion_evidence: IM-343 ~ IM-347 全部完成；prettier --check、deno fmt/lint/check、vitepress build、just _prose（221 页）、just _links（336 页）、just _diagrams（23 页）、api-drift 与 check-api 全部通过。
---

## 目标

参照 Vue 文档“渐进式学习曲线、清晰心智模型、强视觉呼吸感、以读者任务为中心”的标准，全面优化 `docs/` 的深度、广度、语言表达与结构清晰度，解决当前诊断出的五类核心问题：

1. **信息一次倒完，坡度过陡**：核心用法与高阶底层细节（如 `target_program.description`、稀疏矩阵规则、MX/SX 视图）平铺混排，缺乏渐进式分层。
2. **内部契约与防御性声明侵入用户指南**：高频出现“不会自动……”“明确拒绝……”等规格评审口径，缺少“为什么这样设计”与“正确做法是什么”的用户视角引导。
3. **多处核心概念重复解释，缺乏单一权威落点**：`@fr.block`/`@fr.system`/完整路径、`flow_fn` 两段物理流与 `sample_at` 等内容在多个页面大段重叠。
4. **排版缺乏视觉层次**：长段落密集，缺少 VitePress 原生容器（`::: tip`、`::: warning`、`::: details`）对主线与进阶细节进行视觉分层，部分代码片段缺少输出对照。
5. **广度与深度存在结构性断层**：缺少“设计哲学 / 心智模型总览”“典型建模模式与最佳实践（Recipes）”等承上启下内容。

分阶段子任务：
- Phase 1（IM-343）：确立 Vue 风格写作范式与样板页
- Phase 2（IM-344）：重构文档入口与基础主线教程
- Phase 3（IM-345）：重写深度指南主干并消除概念重复
- Phase 4（IM-346）：补齐工程实战广度与案例闭环
- Phase 5（IM-347）：统一生态手册与全站回归验收

## 验收

1. 五个阶段子项（IM-343 ~ IM-347）全部完成并通过用户审阅。
2. `docs/` 全站通过 `just check` 与 `just test`（含 Prettier、`_prose`、`_links`、`_diagrams`、`_snippets`、`_drift`）。

## 当前下一步

已完成。

## 进展

2026-11-22：完成 Phase 1（IM-343）样板页并获确认；完成 Phase 2（IM-344）首页与 `docs/start/` 重构（含 Plot/Graph 实测截图与 `0.3.3` 版本）；完成 Phase 3（IM-345）`docs/guide/` 全部 18 个主干页面重写；完成 Phase 4（IM-346）工程最佳实践、Plot 手册、示例与排障闭环优化；完成 Phase 5（IM-347）legacy 清理、生态手册统一与全站回归验收。

## 历史进展
