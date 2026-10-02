---
id: IM-60
kind: work
group: std
title: 厘清作动器initial_position与状态初始化职责
status: todo
completion_note: ''
completion_evidence: ''
---

## 目标

讨论 SimpleActuatorConfig.initial_position 的有效职责与状态初值契约：当前公开配置会保存该值为参数（expose_params=True），但运行函数不把它自动写入 position。明确应保留手动初始化、删除无效参数还是设计统一状态默认值能力，避免误导用户。本轮不改状态初始化架构。

## 验收

在保持调用者拥有状态向量的运行模型下，确认一致的配置/参数/状态初始化语义；同步实现、中文接口说明、模型调用、运行包默认值与回归。任何新自动初始化能力须另行确认。

## 当前下一步

与用户讨论职责；现行示例显式用 model.x.build 完整路径设置 position，不声称 initial_position 参数会自动生效。

## 进展

源码证据：packages/fly_ruler/python/fly_ruler_std/blocks/actuator/simple.py，仅声明 initial_position 参数，没有读取它来驱动状态；构造 position 时没有初值绑定。新 examples/std/discrete.py 采用手动初始化，并分别检查配置、参数默认值与状态值。文档说明及 docstring 的初始化含义需要与最终裁定同步，保留其他AI的并行修改。

## 历史进展

关联 IM-24，属于现行公开配置职责的真实待裁定问题，不在本轮重新重构 core 的范围内。
