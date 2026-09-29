---
id: IM-1
kind: fact
group: workspace
title: FlyRuler 由内核、标准库与工具链三层组成，包间无反向依赖
source: fly_ruler_docs/docs/dev/architecture.md:3; fly_ruler_docs/docs/dev/architecture.md:5-26
source_kind: 源码
verification: verified
---

## 事实陈述

FlyRuler 分为三层：`fly_ruler_core` 是 Rust 内核（拓扑、分析、编译），`fly_ruler_std` 是建立在其上的 Python 标准库（建模、运行、记录），`fly_ruler_graph` 与 `fly_ruler_plot` 是只读消费产物的 Deno 工具链终端。`fly_ruler_rl` 在 std 与 core 之上提供可选训练环境；`fly_ruler_proto`、`fly_ruler_px4`、`fly_stick` 位于仿真推进链路外侧，分别负责协议与遥测桥接、外部飞控通信、真实输入设备。这些包之间没有反向依赖：内核与标准库不知道工具链、协议层和输入层的存在。
