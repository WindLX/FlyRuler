---
id: IM-120
kind: work
group: core
title: 将默认仿真后端切换为CasADi
status: done
completion_note: 默认CasADi迁移已完成，普通仿真和教程同步；显式后端及有特定算子需求的专题示例保持用途。旧形状/产物断言已修正，全量包、教学示例、模型、文档验证通过。
completion_evidence: packages/fly_ruler/python/fly_ruler_core/compiler/compiler.py; packages/fly_ruler/tests/core/test_backend_typing.py; packages/fly_ruler/tests/examples; models/fr_gtm/examples/simulate.py; docs/guide/concepts/compilation.md; docs/api/core/compiler/index.md
---

## 目标

默认编译、普通仿真和教程采用CasADi，保留显式后端及实时native用途。

## 验收

默认返回CasadiModel；原显式后端测试和普通示例通过，文档及API同步。

## 当前下一步

已完成；等待用户审阅代码。

## 进展

- 2026-10-04：已提交前序审计修改91bc27f、210af8e；默认CasADi和示例迁移已落盘。首轮完整包测试发现旧NumPy类型/产物断言依赖隐式默认，正在逐项按测试用途修正。
- 2026-10-04：默认迁移的全量core/std/release回归1095 passed、4 skipped（已安装依赖时缺失代理情形跳过）；root check-packages及check-models通过。此前8个旧默认/形状断言已修正。文档构建并行执行共享.vitepress临时目录产生竞态失败，改为顺序复跑；未修改站点功能。

## 历史进展
