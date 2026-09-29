---
id: IM-41
kind: fact
group: graph
title: fly_ruler_graph 用单个 Deno 进程提供只读拓扑 API 与图形界面
source: toolkit/fly_ruler_graph/server/app.ts:41
source_kind: 源码
verification: verified
---

## 事实陈述

`fly_ruler_graph` 是读取 core 编译 artifact 的拓扑浏览器，单个 Deno/Hono 进程同时提供 API 与托管前端 `dist/`。它只有两个只读端点：`/api/health` 与 `/api/system`，没有任何写端点；前端用 Vue Flow + dagre 把 `system_ir` 渲染成可下钻的节点图。
