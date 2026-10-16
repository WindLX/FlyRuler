---
id: IM-216
kind: fact
group: core
title: 矩阵资源分离逻辑shape与静态稀疏存储
source: packages/fly_ruler/python/fly_ruler_core/codegen/resources.py; packages/fly_ruler/python/fly_ruler_core/codegen/matrices.py; docs/dev/components/core/09-backend-lowering.md
source_kind: 源码
verification: verified
---

## 事实陈述

统一矩阵入口保留逻辑二维shape；构建作用域内的实数常量与节点矩阵表共用_PreparedMatrix完成布局准备和资源登记，符号、Bool及原作用域外表达式保持既有用法。矩阵表只删除全部节点都严格为零的位置，MatrixResource持有紧凑系数并复用原插值语义，MatrixSparsity仅是资源内部索引。ResourceCatalog一次解码后建立MatrixAnalysis供能力检查与lowering共享，资源渲染返回源码及轴绑定而不修改lowerer状态。CasADi预排CSC后使用原生矩阵运算，JAX/NumPy/Torch使用紧凑内核，端口仍返回普通数组。旧独立稀疏资源、句柄与乘法算子已删除，作者只声明矩阵并使用普通矩阵数学。原理见docs/dev/components/core/09-backend-lowering.md及docs/guide/components/core/02-expressions.md。
