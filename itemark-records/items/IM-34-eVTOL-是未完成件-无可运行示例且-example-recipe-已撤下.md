---
id: IM-34
kind: fact
group: evtol
title: eVTOL 是未完成件：无可运行示例且 example recipe 已撤下
source: models/fr_evtol/README.md:3
source_kind: 源码
verification: verified
---

## 事实陈述

`fr_evtol` 明确定位为在建模型，当前没有可运行示例；仓库已删除空的占位脚本，避免 `just --list` 宣传成功的 no-op 工作流。示例只有在补齐缺失的 force/moment 连接与数值测试后才应恢复，其 justfile 因此不含任何 example-* recipe。
