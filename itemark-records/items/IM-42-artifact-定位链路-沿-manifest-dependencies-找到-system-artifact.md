---
id: IM-42
kind: fact
group: graph
title: artifact 定位链路：沿 manifest dependencies 找到 system artifact
source: toolkit/fly_ruler_graph/server/data.ts:154
source_kind: 源码
verification: verified
---

## 事实陈述

graph 接受 schema-v2 的 system/plan/backend/native/project artifact 目录或其中的 `manifest.json`，也接受 `build/flyruler` 这类 broad build 目录（此时自动选出最近发布的 schema-v2 manifest）。确定入口 manifest 后，它沿 `manifest.dependencies` 的相对路径逐层下钻，直到找到 `kind === "system"` 的 artifact，再据其 `files.system_ir.path` 定位拓扑文件。无法解析 schema-v2 或找不到 system 依赖时直接报错。
