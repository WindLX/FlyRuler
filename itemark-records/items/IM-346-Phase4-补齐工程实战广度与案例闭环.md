---
id: IM-346
kind: work
group: docs
title: Phase 4：补齐工程实战广度与案例闭环
status: done
completion_note: 新增工程最佳实践指南（guide/best-practices.md）并登记导航；重写 guide/observe/plot.md 并嵌入实测多面板截图；优化 examples/index.md、examples/hybrid-system.md 与 guide/diagnostics/{modeling,runtime}.md。
completion_evidence: prettier --write、just _prose（222 页）、vitepress build（8.34s）与 just _links（336 页）全部通过。
---

## 目标

归属父事项 IM-342（前置：IM-345）。补齐文档在工程实践广度上的缺口，打通 `examples/`、`guide/observe/` 与 `guide/diagnostics/`：
1. 补充典型工程模式与最佳实践（如闭环控制架构组织、大型飞行器模块化拆分、多后端交叉验证工作流）。
2. 优化 `examples/` 各案例页的“问题背景 → 关键代码 → 结果解读 → 延伸阅读”结构。
3. 梳理 `guide/diagnostics/` 与 `reference/errors/`，让排障路径更贴近真实报错场景。

## 验收

1. 新增/改写页面均在 `.vitepress/navigation/reader.mts` 正确登记且无死链。
2. 所有示例片段通过 `just _snippets` 实际执行验证。

## 当前下一步

已完成。

## 进展

2026-11-22：新增 `docs/guide/best-practices.md` 并登记于 `reader.mts`；更新 `guide/observe/plot.md`（嵌入 `plot-overview.png`）、`examples/index.md`、`examples/hybrid-system.md` 及 `guide/diagnostics/`；通过格式、正文、构建与链接门禁。

## 历史进展
