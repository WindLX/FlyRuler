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

声明期信号与 IR 以不可变 Arc 共享表达式体；每个根持久化为 DAG v1 局部拓扑节点表，加载恢复共享关系。规范缓存键去除会话 ID，查询内分析按共享节点消重；build_stats 提供实际根节点数、最长依赖深度、累计新建声明节点和 IR 保留节点数。
