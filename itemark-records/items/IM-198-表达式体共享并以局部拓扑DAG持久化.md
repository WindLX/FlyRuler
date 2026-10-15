---
id: IM-198
kind: fact
group: core
title: 表达式体共享并以局部拓扑DAG持久化
source: docs/dev/components/core/15-compilation-resources.md
source_kind: 文档
verification: verified
---

## 事实陈述

声明期信号与IR以不可变Arc共享表达式体；同一表达式根持久化为DAG v1局部拓扑节点表，加载恢复共享关系。规范缓存键去除会话ID，查询内分析按共享节点消重；build_stats分别提供预计展开预算指标与实际存储节点数。
