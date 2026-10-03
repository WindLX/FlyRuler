---
id: IM-48
kind: work
group: core
title: 建立core稳定运行描述与批量模型契约
status: done
completion_note: 完成只读布局/切空间描述、具名结果、共享CasADi Function的DM/SX/MX入口、独立批量模型与下游std/RL迁移。
completion_evidence: core/std完整回归826 passed/4 skipped；实际native标量/B=1/4形状、默认值、空空间、共享时间及保存恢复回归通过；core strict50文件、std78文件通过；RL36项通过。
parent: IM-46
---

## 目标

实现具名函数结果、只读变量布局/存储切空间配对、DM/SX/MX入口、独立BatchModel及批量视图。

## 验收

三后端与SO3时序一致；std不依赖raw plan；B=1/4、空空间、默认值、错误形状与共享标量时间回归通过。

## 当前下一步

已完成；类型契约验证与运行包回归是后续修改入口。

## 进展

## 历史进展
