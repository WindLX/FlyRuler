---
id: IM-39
kind: work
group: core
title: 完善 Rust 算子与 Python 后端 lowering 的语义契约
status: todo
completion_note: ''
completion_evidence: ''
---

## 目标

审视 Rust 算子定义与 NumPy/CasADi/JAX lowering 之间必须同步的知识和扩展步骤，保留三个真实后端 adapter。

## 验收

列出跨语言语义约束和新增算子的变更范围，给出契约验证与职责收敛方案后再实施，不统一为新的数学方言框架。

## 当前下一步

后续专项讨论，本轮不重构算子或 lowering。

## 证据

packages/fly_ruler/rust/src/ir/ops.rs；packages/fly_ruler/python/fly_ruler_core/codegen/python/ 中各 lowering 实现。
