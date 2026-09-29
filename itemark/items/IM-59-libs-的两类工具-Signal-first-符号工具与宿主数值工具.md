---
id: IM-59
kind: fact
group: std
title: libs 的两类工具：Signal-first 符号工具与宿主数值工具
source: packages/fly_ruler_std/src/fly_ruler_std/libs/rotation.py:1-6; packages/fly_ruler_std/src/fly_ruler_std/libs/atmosphere.py:1-6; packages/fly_ruler_std/src/fly_ruler_std/libs/linear_system/__init__.py:1-4; packages/fly_ruler_std/src/fly_ruler_std/libs/units.py:1-5
source_kind: 源码
verification: verified
---

## 事实陈述

`libs` 内部按"是否构造 Signal 表达式"再分两类：rotation、coordinates、atmosphere 是 Signal-first 的符号工具，只构造 `fly_ruler_core.Signal` 并声明供 `@fr.block` 内部使用，不绑定任何具体后端；units 与 linear_system 则是宿主侧纯数值工具，直接基于 numpy/scipy 求值，其中 linear_system 对标 MATLAB Control System Toolbox，分分析、设计、规范型、变换四类功能。因此前者进入编译图，后者只在宿主脚本与线性化后处理中使用。
