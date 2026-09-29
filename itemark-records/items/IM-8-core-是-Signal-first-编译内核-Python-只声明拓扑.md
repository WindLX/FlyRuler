---
id: IM-8
kind: fact
group: core
title: core 是 Signal-first 编译内核，Python 只声明拓扑
source: fly_ruler_docs/docs/api/core-api.md:3; packages/fly_ruler_core/README.md:3
source_kind: 源码
verification: verified
---

## 事实陈述

`fly_ruler_core` 把"建模"与"计算"分开：Python 侧只用 `@fr.block` / `@fr.system` 声明 Block、端口连接与参数，产出 `SystemIr`；拓扑校验、路由、布局、调度、执行计划与诊断全部由 Rust 完成。用户不继承 `Block` / `System` 基类，也不参与编译分析，因此同一份声明可以被不同后端重复编译，Python 侧只是声明层与结果消费层。
