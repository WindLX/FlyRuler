---
id: IM-39
kind: fact
group: plot
title: 列名契约 category:path[index] 决定变量树，系统列被排除
source: toolkit/fly_ruler_plot/server/data.ts:12
source_kind: 源码
verification: verified
---

## 事实陈述

plot 的 Parquet 列名约定为 `category:path[index]`，服务端据此把扁平的列集合重建为按 category 分组的变量树，带 `[index]` 的列被收进同一变量并按索引排序。系统列 `batch`/`step`/`time` 与不含 `:` 的列被显式排除在变量树之外，只作为批次筛选与时间范围字段使用。这条契约要求 Parquet metadata、HTTP schema 与前端 types 三处保持同步。
