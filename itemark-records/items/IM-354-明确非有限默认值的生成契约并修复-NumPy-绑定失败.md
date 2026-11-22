---
id: IM-354
kind: work
group: core
title: 明确非有限默认值的生成契约并修复 NumPy 绑定失败
status: done
completion_note: 支持非有限数值默认值。在声明进入 Rust 之前通过数值资产保存整个默认值（含标量）；有限值继续沿用现有编码和大小阈值。
completion_evidence: packages/fly_ruler/tests/core/test_program_pipeline.py::test_nonfinite_defaults_survive_preparation_and_numpy_binding 在阈值 0、1024 下验证真实准备、保存、describe、NumPy 路径绑定及输出；相关行为测试共 23 项通过，just _check-python-core 和 core API 文档漂移检查通过。
---

## 目标

确定非有限数值默认值从声明、准备到生成 Python 源码的语义，避免绑定执行时遇到未定义的浮点字面量。

## 验收

用含非有限参数默认值的真实模型验证：若允许，NumPy 生成模块须可绑定且默认值与准备模型一致；若明确不支持，则声明或准备阶段给出可定位的错误，不能在 exec 时才报 NameError。

## 当前下一步

已验收。若旧模型计划中的非有限值已变为 null，需从原始声明重新构建产物。

## 进展

在 [[IM-352]] 验收中独立观察到：标量参数 default=[float("inf")] 的 NumPy 生成源码包含 np.array([nan])，绑定在 exec 时报 NameError。外置数组的部署描述读取与数值保存已有单独回归。
根因在 JSON 边界：修复前，默认阈值下参数 [-Inf, NaN, 0.5, +Inf] 在 prepare 后成为 [NaN, NaN, 0.5, NaN]；阈值设为 0 时数组保真，但标量 +Inf 仍变为 NaN。修复后标量和数组均保留原值，生成模块读取资产而非裸 nan 字面量。
