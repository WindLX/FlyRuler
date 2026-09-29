---
id: IM-17
kind: term
group: core
title: Signal
aliases: 信号
source: fly_ruler_docs/docs/dev/architecture.md:140
---

## 定义

Signal 是 FlyRuler 中跨 Block 传递的唯一数据单位：每个端口的连接在编译期被映射到扁平向量空间中的一段，`VectorLayout` 与 `SignalMapping` 决定其位置与宽度。
