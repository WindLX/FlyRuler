---
id: IM-343
kind: work
group: docs
title: Phase 1：确立 Vue 风格文档写作范式与样板页
status: done
completion_note: 确立 Vue 风格写作范式，完成 guide/index.md 与 guide/concepts/modeling.md 两篇样板页并获用户审阅通过。
completion_evidence: prettier、just _prose（220 页）、just _links（333 页）、vitepress build 全部通过，用户明确确认进入 Phase 2。
---

## 目标

归属父事项 IM-342。确立 FlyRuler 文档的统一写作范式（一句话定位 → 最小可运行/心智图解 → 核心主线 → `::: tip / warning / details` 分层补充 → 下一步），并精修 2 篇核心样板页验证效果与门禁兼容性。

## 验收

1. 样板页 `docs/guide/index.md` 与 `docs/guide/concepts/modeling.md` 完成 Vue 风格重构并保留既有外部引用锚点（`{#用户手册}`、`#块与系统的描述`）。
2. 样板页通过 Prettier 格式化、`just _prose`、`just _links` 与 `vitepress build`。
3. 用户确认样板页风格与信息分层节奏，作为后续阶段改写基线。

## 当前下一步

已完成。

## 进展

2026-11-22：完成 `docs/guide/index.md` 与 `docs/guide/concepts/modeling.md` 精修：拆分为渐进式主线、引入 `::: tip`/`::: warning`/`::: details` 容器分层、去除防御性规格口吻并保持单行段落规范；已通过 `prettier --write`、`just _prose`（220 页）、`just _links`（333 页）及 `vitepress build`。

## 历史进展
