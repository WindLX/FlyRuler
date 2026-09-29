---
id: IM-20
kind: term
group: core
title: artifact
aliases: 编译产物,编译缓存
source: packages/fly_ruler_core/python/fly_ruler_core/artifact_store.py:1-17
---

## 定义

artifact 是编译阶段按内容寻址落盘的产物及其 manifest，可跨进程持久化与恢复，也是 `fly_ruler_graph` 与 `fly_ruler_plot` 读取编译结果时的输入。
