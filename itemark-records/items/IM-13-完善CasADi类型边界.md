---
id: IM-13
kind: work
group: std
title: 完善CasADi类型边界
status: done
completion_note: CasADi模块级skip已移除，第三方边界局部显式收窄；core/std/GTM/F16类型检查及相关真实数值回归通过，未修改公共接口与说明性注释。
completion_evidence: packages/fly_ruler/build/reports/im13-checks.log：core41/std77/GTM29/F1626个文件类型检查通过；solver14/native ground contact8/GTM backends23/F16 backends9个回归通过。
---

## 目标

本轮完善 CasADi 3.8+ 的第三方类型边界，移除模块级跳过导入；保持 core 严格类型和公共接口、数值语义，不引入新的 Any 或全局忽略。

## 验收

明确 SX/DM/MX、Function 调用返回值等边界类型；core/std/GTM/F16 mypy及真实跨后端回归通过；不改变数值语义。

## 当前下一步

类型修正已由IM-10最终六环境及glibc2.28完整wheel验收覆盖；上游类型后续变化按实际边界维护。

## 进展

本轮依赖下限提升为 CasADi 3.8.1，新版带有stubs；模块级 follow_imports=skip 保留此前检查边界，core strict未降低。本项属于后续类型优化，不阻断当前数值验收。
- 2026-10-01：局部类型修正已移除四份配置的CasADi skip；core/std mypy分别通过41/77个文件。共享docstring编辑曾短暂引发语法错误，未干预；待文件稳定后重跑模型与完整数值验收。

## 历史进展
