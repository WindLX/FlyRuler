---
id: IM-15
kind: work
group: evtol
title: 补齐eVTOL推进与气动力闭环
status: todo
completion_note: ''
completion_evidence: ''
---

## 目标

在后续模型开发中补齐 eVTOL 推进和气动力连接，以及有依据的转速参数，建立可运行仿真。

## 验收

物理参数来源明确，系统力与力矩连接完整，有真实可运行示例与跨后端数值回归，才能声明可仿真。

## 当前下一步

等待本轮文档交付后明确模型设计与参数依据，不将 RPMMax=None 视为物理默认值。

## 进展

默认配置构造已修复；RPMMax=None 表示未定标，系统当前未使用该字段。推进与气动力仍未接齐，本轮不扩展功能。

## 历史进展
