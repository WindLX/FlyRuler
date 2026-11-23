---
id: IM-357
kind: work
group: core
title: 构建时关闭全模型 effect 并裁切专属诊断计算
status: done
completion_note: 实现顶层 BuildOptions(include_effects=False)，默认保留诊断；关闭时不登记诊断根，但保持声明回调、名称与元数据校验。更新指南、开发说明与生成的 API 文档。
completion_evidence: packages/fly_ruler/tests/core/test_effect_build_options.py 与 test_effect_metadata.py：31 项通过，test_build_options.py：2 项通过。下游真实 AngularControlLaw 临时环境 CasADi 验收：7 项诊断归零，3 组输入 u 的最大绝对差为 0；continuous_fn 指令 62→37，不再调用 E1 的 linear_solve，E2 额外的矩阵乘与残差不再可达；gtm_bounded_lsq3 与 u 的依赖图保留。可重跑的本地探针与原始输出：results/im-357/accept.py、results/im-357/casadi.log。just check-docs、Rust fmt/Clippy、Ruff、core strict mypy 通过。
---

## 目标

用顶层 BuildOptions(include_effects=False) 生成整树无诊断出口的模型，默认保留现有契约。声明决定公开布局；目标生成复用现有依赖切片。

## 验收

用 AngularControlLaw 的 E1 无约束诊断求解与 E2 事后残差验证：两种真实可执行模型的 u 一致，关闭后 effect 布局为空；执行图无两条诊断专属计算，而共享增益、请求残差和输出分配仍参与运算。核对嵌套声明和保存/恢复，更新使用指南、开发说明与 API。

## 当前下一步

已完成；本工单无待办。
