---
id: IM-104
kind: work
group: graph
title: 对齐 graph healthCheck 前端类型与后端 /api/health 响应
status: todo
completion_note: ''
completion_evidence: ''
---

## 目标

`toolkit/fly_ruler_graph/src/api/client.ts:26` 把 `/api/health` 的响应类型声明为 `{ status: string; file: string }`，而 `toolkit/fly_ruler_graph/server/app.ts:41-47` 实际返回 `{ status, artifact, system }`。前端类型与后端响应不一致，读取 `file` 会得到 undefined。对齐两端，选择改后端补 `file` 或改前端类型。

## 验收

- `client.ts` 的 `healthCheck` 返回类型与 `server/app.ts` 的 `/api/health` 响应字段一致。
- 子仓 type check 与既有测试通过。

## 当前下一步

确认 `/api/health` 的字段是否被前端消费，再决定改哪一侧。
