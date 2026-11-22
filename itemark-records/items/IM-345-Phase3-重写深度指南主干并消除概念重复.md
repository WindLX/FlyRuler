---
id: IM-345
kind: work
group: docs
title: Phase 3：重写深度指南主干并消除概念重复
status: done
completion_note: '系统重写 docs/guide/ 全部 18 个主干页面（modeling 5 页、runtime 4 页、concepts 2 页、analysis 3 页、delivery 4 页），消除多处概念重复，引入渐进式分层与 ::: details/tip/warning 容器，保留全部既有锚点与教学片段引用。'
completion_evidence: prettier --write、just _prose（221 页）、just _links（335 页）与 vitepress build（8.37s）全部通过。
---

## 目标

归属父事项 IM-342（前置：IM-344）。系统重写 `docs/guide/` 主干章节（`concepts/`、`modeling/`、`runtime/`、`analysis/`、`delivery/`）：
1. 为每个核心概念确立唯一权威落点（如 `@fr.block`/`@fr.system`/路径归 `concepts/modeling.md` 与 `modeling/compose.md`；`flow_fn`/时序归 `concepts/state-timing.md`），消除多页大段重复。
2. 将底层自省、稀有边界条件、数学形式化推导下沉至 `::: details` 或独立进阶小节，保持主线 80% 场景清晰流畅。
3. 把“防御性契约声明”改写为面向用户任务的正向引导。

## 验收

1. `docs/guide/` 主干各章完成改写且无大段概念重复，保留所有既有站内锚点。
2. 通过 `just _prose`、`just _links`、`just _snippets` 与 `vitepress build`。

## 当前下一步

已完成。

## 进展

2026-11-22：完成 Phase 3 第一批 `docs/guide/modeling/` 全部 5 页（`compose.md`、`standard-blocks.md`、`expressions.md`、`signal-math.md`、`operators.md`）重写，消除与 `concepts/modeling.md` 的基础重复，嵌入 `fr-graph` 拓扑截图，并将高阶细节收进 `::: details`；已通过 `prettier`、`just _prose`（221 页）、`just _links`（335 页）与 `vitepress build`。
2026-11-22：完成 Phase 3 第二批 `docs/guide/runtime/` 全部 4 页（`run.md`、`loops.md`、`environments.md`、`recording.md`）与 `docs/guide/concepts/state-timing.md` 重写，分离执行函数/变量视图与混合时序职责并消除 `flow_fn` 与 `sample_at` 重复；已通过 `prettier`、`just _prose`（221 页）、`just _links`（335 页）与 `vitepress build`。
2026-11-22：完成 Phase 3 第三批 `docs/guide/analysis/`（`physics.md`、`linear-systems.md`、`trim-linearize.md`）、`docs/guide/concepts/compilation.md` 与 `docs/guide/delivery/`（`compile-options.md`、`compile-budget.md`、`extend.md`、`artifacts.md`）全部 8 页重写，分离后端基础概念与高阶编译/交付细节；已通过 `prettier`、`just _prose`（221 页）、`just _links`（335 页）与 `vitepress build`。

## 历史进展
