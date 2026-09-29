---
id: IM-37
kind: fact
group: plot
title: plot 只读已落盘的 Parquet，不维护 live 仿真通道
source: toolkit/fly_ruler_plot/AGENTS.md:3
source_kind: 配置
verification: verified
---

## 事实陈述

`fly_ruler_plot` 定位为面向落盘 Parquet 仿真数据的浏览器，数据通常由 std `Recorder` 写出，语义来自 core/std 的模型结构。它自身不含求解器或模型，不订阅运行中的仿真，只是把 Parquet 读成数据集再经 DuckDB 查询暴露给前端；SSE 仅广播数据目录变化通知，不是仿真数据实时流。
