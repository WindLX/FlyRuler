---
id: IM-5
kind: fact
group: workspace
title: 通用物理只在 std 实现一次，模型复用而不复制方程
source: fly_ruler_docs/docs/guide/blocks/physics/ground-contact.md:3; packages/fly_ruler_std/AGENTS.md:16
source_kind: 源码
verification: verified
---

## 事实陈述

通用物理只由 `fly_ruler_std` 实现一次（刚体动力学、重力、大气、风场、地面接触等），各飞行器模型通过配置参数表达差异而不复制方程：例如 GTM、F-16 与 fr_quad 共享完全相同的接触方程和后端实现，只通过接触点数量、FRD 安装位置、刚度、阻尼与摩擦系数区分起落架。这条约束的后果是修正物理行为应改 std，而不是在各模型里分别打补丁。
