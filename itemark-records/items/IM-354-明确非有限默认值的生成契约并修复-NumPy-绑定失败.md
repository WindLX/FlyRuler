---
id: IM-354
kind: work
group: core
title: 明确非有限默认值的生成契约并修复 NumPy 绑定失败
status: todo
completion_note: ''
completion_evidence: ''
---

## 目标

确定非有限数值默认值从声明、准备到生成 Python 源码的语义，避免绑定执行时遇到未定义的浮点字面量。

## 验收

用含非有限参数默认值的真实模型验证：若允许，NumPy 生成模块须可绑定且默认值与准备模型一致；若明确不支持，则声明或准备阶段给出可定位的错误，不能在 exec 时才报 NameError。

## 当前下一步

对比内联与外置默认值，定位非有限值经过 Rust 计划及 Python 字面量渲染时发生变化的位置，再决定支持边界。

## 进展

在 [[IM-352]] 验收中独立观察到：标量参数 default=[float("inf")] 的 NumPy 生成源码包含 np.array([nan])，绑定在 exec 时报 NameError。外置数组的部署描述读取与数值保存已有单独回归。
