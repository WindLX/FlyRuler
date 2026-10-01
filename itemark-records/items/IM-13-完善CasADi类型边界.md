---
id: IM-13
kind: work
group: std
title: 完善CasADi类型边界
status: todo
completion_note: ''
completion_evidence: ''
---

## 目标

在后续维护中完善 CasADi 3.8+ 的第三方类型边界，替代当前按旧未带stubs环境保留的模块级跳过导入。核心业务类型保持严格，不引入新的 Any 或全局忽略。

## 验收

明确 SX/DM/MX、Function 调用返回值等边界类型；core/std/GTM/F16 mypy及真实跨后端回归通过；不改变数值语义。

## 当前下一步

在文档与项目规范化交付后，审阅 runtime/backend.py、codegen/casadi、trim/linearize 与上游stubs，决定最小显式转换方案。

## 进展

本轮依赖下限提升为 CasADi 3.8.1，新版带有stubs；模块级 follow_imports=skip 保留此前检查边界，core strict未降低。本项属于后续类型优化，不阻断当前数值验收。

## 历史进展
