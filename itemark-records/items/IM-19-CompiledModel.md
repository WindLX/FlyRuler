---
id: IM-19
kind: term
group: core
title: CompiledModel
aliases: 编译产物运行时对象
source: fly_ruler_docs/docs/dev/architecture.md:143
---

## 定义

CompiledModel 是编译产物在 Python 侧的运行时对象，向用户暴露 `continuous_fn`、`discrete_fn`、`constrain_fn`，是仿真推进与 RL 环境的唯一执行入口。
