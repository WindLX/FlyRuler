---
id: IM-11
kind: fact
group: core
title: NumPy / CasADi / JAX 三后端共享同一份编译产物与三函数契约
source: fly_ruler_docs/docs/dev/architecture.md:143; packages/fly_ruler_core/AGENTS.md:17-19
source_kind: 源码
verification: verified
---

## 事实陈述

`NumPy`、`CasADi`、`JAX` 三个 Python CodeGen 后端消费同一份 `PyCompiledPlan`，各自生成 `CompiledModel` 的 `continuous_fn`、`discrete_fn`、`constrain_fn`。三者语义必须一致（符号表达式不做 Python 真值分支），因此换后端只改变执行方式、不改变模型行为。core 同时维护 native Python、C++ project 与 PX4 module codegen，生成文件由模板产生。
