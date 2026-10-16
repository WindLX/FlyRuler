---
id: IM-103
kind: work
group: core
title: 升级现有声明IR支持采样整拍
status: todo
completion_note: ''
completion_evidence: ''
parent: IM-100
depends_on:
- IM-101
dropped: true
---

## 目标

原有系统声明完整整拍，各后端一次命令、两段流、一次更新。

## 验收

通过正式规格对应的公开边界回归，记录实际命令、结果与证据。

## 当前下一步

用户已明确撤销采样整拍组合需求，本事项已废弃，不再实施。已交付的通用物理流见[[IM-101]]/[[IM-102]]。

## 进展

- 2026-10-04：按用户要求撤回固定角色sampling实现：api/sampling.py、专用生成器模板和测试已删除；Rust专用IR/plan/FFI及schema变更已撤回，仅保留通用time运算。候选表达式设计与交互情景保存在 python/fly_ruler_core/api/step-composition.prototype.html（路径前缀 packages/fly_ruler），不纳入正式API与docs导航。等待原型讨论再落实第二项。
- 2026-10-04：原型最终位置：packages/fly_ruler/python/step-composition.prototype.html，与core包相邻但置于包外，避免进入wheel。纯HTML内存演示，JS语法检查通过；未做浏览器交互验证（本地file协议被内置浏览器阻止）。
- 2026-10-04：需求出处核对：下游 docs/upstream_sampled_runtime_ticket.md 第45行整拍组合入口、第57行单次native batch、第63行整拍Jacobian；closed_loop_model.md 第80–84行说明Python组合可运行但不满足其单模型验收。第二需求是下游要求的分析/部署产物，并非普通仿真必需。fr.flow嵌入system只是未采纳的候选，不是工单指定接口。非端点延迟的两段RK4通常8次RHS，相比单段4次的增加来自时序/数值合同，编译组合不应额外再积分。
- 2026-10-04：废弃（用户明确关闭第二项采样组合需求，不再实现。第一项物理流及其持久化、验证归IM-101/IM-102。）
