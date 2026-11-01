---
id: IM-236
kind: fact
group: std
title: Graph以std runtime只读拓扑工具随Python包发行
source: packages/fly_ruler/python/fly_ruler_std/runtime/graph/; packages/fly_ruler/python/fly_ruler_core/artifacts/topology.py; packages/fly_ruler/pyproject.toml; .github/workflows/build-wheels.yml
source_kind: 源码
verification: verified
---

## 事实陈述

Graph 是 fly_ruler_std.runtime.graph 的只读模型拓扑工具，Python 模型从内存检查视图取得快照，磁盘输入由 core 共用清单规则只读取并校验拓扑；Starlette/Uvicorn 提供网页，fr-graph 由 Python wheel 的 project.scripts 注册，静态资源随 wheel/sdist 分发，不再使用 Deno 后端或独立二进制发行。
