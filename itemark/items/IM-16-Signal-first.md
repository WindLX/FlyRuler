---
id: IM-16
kind: term
group: workspace
title: Signal-first
aliases: 信号优先建模
source: fly_ruler_docs/docs/api/core-api.md:3
---

## 定义

Signal-first 是 FlyRuler 的建模范式：用户只声明由 Block、端口与连接构成的拓扑，模型语义在编译期被 lower 成扁平 Signal 向量与静态执行计划，运行时不再解释 Python 对象。
