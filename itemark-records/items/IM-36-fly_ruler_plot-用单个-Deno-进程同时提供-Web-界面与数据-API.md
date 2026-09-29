---
id: IM-36
kind: fact
group: plot
title: fly_ruler_plot 用单个 Deno 进程同时提供 Web 界面与数据 API
source: toolkit/fly_ruler_plot/server/app.ts:35
source_kind: 源码
verification: verified
---

## 事实陈述

`fly_ruler_plot` 是单进程工具：一个 Deno/Hono 应用同时承载数据 API（`/api/*`，由 DuckDB 查询引擎支撑）、SSE 事件通道与前端静态资源。前端 `dist/` 由同一个 Hono app 托管，未知路由做 SPA fallback 回 `index.html`。开发时才拆成两个进程（Deno 后端 + Vite 前端），生产形态仍是单进程。
