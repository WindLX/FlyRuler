---
id: IM-14
kind: fact
group: core
title: core 非目标：不做图形化编辑、实时调度、分布式计算与气动数据库
source: fly_ruler_docs/docs/dev/architecture.md:153-160
source_kind: 源码
verification: verified
---

## 事实陈述

core 明确不承担四类能力：图形化建模编辑器（`fly_ruler_graph` 是只读拓扑浏览，不支持编辑）、实时仿真调度器、分布式计算、内置气动数据库。边界内的扩展方式只有三种：新增 Block（在 std 中实现）、在 `check.rs` 与 `artifact.rs` 之间插入分析步骤、或通过 `ffi/` 暴露稳定抽象而不直接映射内部结构。
