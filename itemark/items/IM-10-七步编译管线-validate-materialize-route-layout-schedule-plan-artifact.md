---
id: IM-10
kind: fact
group: core
title: 七步编译管线：validate → materialize → route → layout → schedule → plan → artifact
source: fly_ruler_docs/docs/dev/architecture.md:129-143; fly_ruler_docs/docs/dev/architecture.md:147-151
source_kind: 源码
verification: verified
---

## 事实陈述

每次编译都走固定的七步：validate（端口连接、维度/类型与接口契约，产出 `Diagnostic`）→ materialize（`SystemIr` 实例化为 Rust `Topology`）→ route（解析连接并穿透代理链路）→ layout（逻辑端口映射到扁平向量空间，系统级输入输出按暴露名称排序分配 offset，避免 `HashMap` 迭代顺序造成跨进程布局漂移）→ schedule（按拓扑依赖生成 Block 执行顺序）→ plan（生成 `BlockContext`、`SlicePlan`、`VariableSpacePlan` 等）→ artifact（打包为 `PyCompiledPlan`）。每一步输入输出独立可测，新增分析步骤只能插入 `check.rs` 与 `artifact.rs` 之间。
