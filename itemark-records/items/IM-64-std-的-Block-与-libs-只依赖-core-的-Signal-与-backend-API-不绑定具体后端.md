---
id: IM-64
kind: fact
group: std
title: std 的 Block 与 libs 只依赖 core 的 Signal 与 backend API，不绑定具体后端
source: packages/fly_ruler_std/AGENTS.md:14-15; packages/fly_ruler_std/AGENTS.md:17
source_kind: 源码
verification: verified
---

## 事实陈述

std 的 Block 与 libs 只使用 core 的 Signal 运算和 backend API，不直接绑定 NumPy / CasADi / JAX 的具体实现；这条边界是同一份 Block 声明能被三个后端一致编译的前提。与之配套的限制是 CasADi 符号路径不依赖 Python 真值判断，JAX 路径避免数据相关分支与动态 shape。runtime 公共 API 变化需同步 examples、下游模型与文档。
