---
id: IM-63
kind: work
group: core
title: 明确JAX默认float32与显式float64契约
status: done
completion_note: JAX生成浮点常量不再强制请求float64，默认float32并尊重用户显式x64；新进程回归验证两种精度、十步混合状态、缓存及搬迁运行包，正式正文和自动API同步。
completion_evidence: packages/fly_ruler/tests/core/test_jax_precision.py; packages/fly_ruler/tests/core/test_jax_runtime.py; packages/fly_ruler/python/fly_ruler_core/codegen/python/numpy_lowering.py; docs/guide/concepts/compilation.md; docs/guide/installation.md; docs/api/core/jax_runtime.md
parent: IM-1
---

## 目标

JAX 后端沿用 JAX 默认 float32，不在 FlyRuler 内自动开启 x64；用户需要 float64 时在初始化 JAX 前显式设置。修正生成浮点常量的强制 float64 请求，同步公开说明及正文。

## 验收

新进程在未设置 JAX_ENABLE_X64 时，模型视图、默认值和连续/离散函数使用 float32，十步轨迹在单精度容差内通过，无强制 float64 截断警告；用户显式开启 x64 时使用 float64并通过双精度容差。保存搬迁/缓存恢复保持当前进程精度，不自动写环境变量；核心类型及既有三后端回归通过；正式文档和自动参考区分默认精度与验收配置。

## 当前下一步

本事项已完成并归档。原下一步与能力边界保留在历史进展；新需求或环境敏感验证以独立事项接续，不重新打开已交付范围。

## 进展

2026-10-03：源码jax_runtime.py只设置显式policy字段；JAXRuntime.array/zeros沿用JAX浮点配置。numpy_lowering.literal对JAX也生成jnp.float64，默认f32时会请求被禁用的精度。工程测试和示例为严格跨后端对比显式启用CPU/x64，不代表发行库的默认设置。
2026-10-03：新增默认f32新进程测试先复现jnp.float64截断UserWarning（提升为错误）；lowering改为jnp.asarray(..., dtype=float)，NumPy保持np.float64。默认与显式x64均验证连续/离散返回、x/xd/u/p视图、参数和状态默认、十步轨迹、缓存复用及保存后搬迁恢复；to_numpy宿主数组保持公开float64契约，但不恢复f32损失精度。相关代码生成/三后端/资源/运行契约回归264 passed，4个既有CasADi FutureWarning；core strict 50文件及15教学源类型通过，release脚本检查通过。root just check-docs通过（227页面、31子模块事实源、153正文、API/docstring问题0、全部八包API漂移通过）。16处人工正文修正默认精度与高精度验收配置的区别，保留示例CPU/x64及region标记。CPU实测，不声称GPU或新wheel发行已验收。

## 历史进展

归档时保留原下一步：实现与文档已完成。本次变更在已发布0.1.0之后的源码中，未提升版本或再次发布；下一补丁发行由发布技能接续。IM-52的SAC buffer显式dtype契约保持独立待办。需要float64的用户在首次导入JAX前显式启用x64。
