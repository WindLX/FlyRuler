---
id: IM-226
kind: fact
group: core
title: Subnormal策略归属执行target与线程作用域
source: docs/dev/components/core/09-backend-lowering.md
source_kind: 文档
verification: verified
---

## 事实陈述

Subnormal策略属于执行target而非数学Block或编译优化：native scalar、batch和独立C++共同使用默认inherit、可选flush_to_zero的线程作用域guard。inherit不读写浮点控制寄存器；首版flush适配支持FTZ/DAZ的x86_64，仅临时改变这两项控制位，恢复时保留新sticky异常标志和其他控制。OpenMP在每个实际worker内管理作用域，不能只设置调用线程；数学图、AD和资源ABI不改变，策略进入产物身份与归档契约。其他backend保留自身环境，PX4当前只接受inherit。
