---
id: IM-86
kind: fact
group: core
title: 编译产物目录布局与 schema 版本的差异
source: python/fly_ruler_core/artifacts/store.py:488-498；实测 packages/fly_ruler/build/reports/round-final-wheel/py3.12-uv/complete/artifacts/Root/dddbea51ee3ae5bb94a16c6ead6810c77169ef6975432a4d9e3ae724f2d0554b/（schema 2 用 backends/）
source_kind: 实测
verification: verified
---

## 事实陈述

编译产物根下的布局随 schema 版本不同：新 schema 由 `artifacts/store.py:488-498` 写为 `<root>/<模型名>/<system_key>/programs/<backend>/<program_key>/`，磁盘上 schema 2 的真实产物则是 `<root>/<模型名>/<system_key>/backends/<backend>/<key>/`，二者都伴随 `<system_key>/system/{manifest.json,system_ir.json}` 与 `<system_key>/plans/<plan_key>/`。
`system_key` 是 sanitize 后的模型名目录下的哈希目录名；`manifest.json` 的 key 字段等于所在目录名，backend manifest 的 dependencies.plan 指向 `../../../plans/<plan_key>/manifest.json`，plan manifest 的 dependencies.system 指向 `../../system/manifest.json`。
`manifest.json` 只含 schema_version、key、kind、files（含 system_ir 的 path/checksum/size）与 dependencies，不含任何端口元数据；端口字段只在 system_ir.json 中。
解析产物时应按 manifest 声明读取（要求存在 key/kind/files.system_ir.path，schema_version 2/3/4 均可），不可硬编码单一版本或单一目录名。
