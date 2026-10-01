---
id: IM-3
kind: work
group: workspace
title: 恢复四模型可验证基线
status: done
completion_note: 默认配置修复和四模型相关窄验证完成；eVTOL 未完成仿真能力保留明确边界。
completion_evidence: 四仓 just check；quad 20+12+3 项，GTM 两项，F16 5+1 项，eVTOL 两项回归通过；修改已本地提交。
parent: IM-2
---

## 目标

审阅quad、GTM、F16、eVTOL既有修改，核实eVTOL默认构造与CPU/JAX配置问题，只修复基线缺陷。

## 验收

当前修改可解释；默认构造有回归；相关窄测试和检查有实际结果，未完成功能保持明确状态。

## 当前下一步

随统一工作区迁移复验环境和路径，不扩展 eVTOL 功能。

## 进展

2026-10-01：按用户确认的实施方案建立事项；尚未完成验收。
- 2026-10-01：eVTOL 默认配置缺少 RPMMax 已以未定标 None 修复并有两项回归；四模型静态检查通过。现有 NumPy 安装异常，隔离安装同版正常，正在恢复环境完成数值验收。

## 历史进展
