---
id: IM-63
kind: fact
group: std
title: 配平与线性化是 runtime 中仅限 CasADi 后端的能力，共享切片基础设施
source: packages/fly_ruler_std/src/fly_ruler_std/runtime/trim/solver.py:1-5,21-32; packages/fly_ruler_std/src/fly_ruler_std/runtime/linearize/solver.py:17,23
source_kind: 源码
verification: verified
---

## 事实陈述

`TrimSolver` 与 `LinearizationSolver` 都只接受用 CasADi 后端编译的 `CompiledModel`，运行期显式校验 backend 身份后才在 CasADi 符号表达式上求稳态配平点（NLP/IPOPT）或操作点 Jacobian (A,B,C,D)；这是 runtime 中唯一要求特定后端的能力，其余 runtime 服务对后端中立。LinearizationSolver 直接复用 trim 的变量切片构造，因此配平与线性化共享同一套模型布局解释，而不是各自重新推导。
