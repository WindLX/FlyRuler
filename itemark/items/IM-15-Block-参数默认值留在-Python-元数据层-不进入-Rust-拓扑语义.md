---
id: IM-15
kind: fact
group: core
title: Block 参数默认值留在 Python 元数据层，不进入 Rust 拓扑语义
source: fly_ruler_docs/docs/dev/architecture.md:145
source_kind: 源码
verification: verified
---

## 事实陈述

Block 参数默认值不存在于 Rust 拓扑语义中，而是留在 Python 元数据层、由 core 在编译阶段收集：`model.p.default()` 读取默认向量，`model.p.build({...})` 在缺参时自动填充。因此调整默认值不会改变拓扑或编译计划，只改变最终送进 `CompiledModel` 的数值。
