---
id: IM-347
kind: work
group: docs
title: Phase 5：统一生态手册与全站回归验收
status: done
completion_note: 彻底清理 legacy 路由映射与脚本逻辑（删除 [legacy].md、[legacy].paths.ts、.vitepress/legacy.json，清理 check_links.ts、package.json、AGENTS.md、README.md 并修复 _core.pyi 死链后重新生成 api/core），统一 guide/handbooks.md 与 guide/index.md 互链，完成全站门禁总验。
completion_evidence: prettier --check（--prose-wrap never）、deno fmt/lint/check、vitepress build（11.42s）、just _prose（221 页）、just _links（336 页）、just _diagrams（23 页无裁切）、fr-docs-dev api-drift 与 check-api（缺口 0 个）全部通过。
---

## 目标

归属父事项 IM-342（前置：IM-346）。统一生态组件概览页（`guide/handbooks.md`、`guide/components/`）、术语表（`reference/index.md`）与开发者手册（`dev/`）的口吻与互链，完成全站最终回归验收。

## 验收

1. 生态索引页与术语表准确反映优化后的指南落点。
2. 在 `docs/` 运行完整门禁 `just test`（含 `_build`、格式、`_links`、`_prose`、`_diagrams`、`_snippets`、`_api`、`_docstrings`、`_drift`）全部通过。

## 当前下一步

已完成。

## 进展

2026-11-22：清理全部 legacy 迁移机制与死链，优化 `guide/handbooks.md`，完成全站构建、格式、正文、链接、Mermaid 图示与 API 漂移/docstring 验收。

## 历史进展
