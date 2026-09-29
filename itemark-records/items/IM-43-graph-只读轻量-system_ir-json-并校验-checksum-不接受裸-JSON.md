---
id: IM-43
kind: fact
group: graph
title: graph 只读轻量 system_ir.json 并校验 checksum，不接受裸 JSON
source: toolkit/fly_ruler_graph/server/data.ts:111
source_kind: 源码
verification: verified
---

## 事实陈述

graph 只读取 system artifact 里的轻量 `system_ir.json`，并用 SHA-256 比对它的内容与 manifest 中登记的 checksum，不一致即拒绝加载。它不接受脱离 manifest 的裸 JSON，也不会把压缩的可执行 plan 或外部数值 payload 载入浏览器。这一只读边界使 graph 只能展示编译器已发布的拓扑，而不能凭空拼装系统。
