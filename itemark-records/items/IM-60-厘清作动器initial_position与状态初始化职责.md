---
id: IM-60
kind: work
group: std
title: 厘清作动器initial_position与状态初始化职责
status: in_progress
completion_note: ''
completion_evidence: ''
---

## 目标

讨论 SimpleActuatorConfig.initial_position 的有效职责与状态初值契约：当前公开配置会保存该值为参数（expose_params=True），但运行函数不把它自动写入 position。明确应保留手动初始化、删除无效参数还是设计统一状态默认值能力，避免误导用户。本轮不改状态初始化架构。

## 验收

在保持调用者拥有状态向量的运行模型下，确认一致的配置/参数/状态初始化语义；同步实现、中文接口说明、模型调用、运行包默认值与回归。任何新自动初始化能力须另行确认。

## 当前下一步

完成全部生产Block的初态/配置/参数消费审计并汇总逐Block证据，再与用户讨论统一状态默认值或移除无效初值参数的取舍；在选择确认前不修改实现。

## 进展

源码证据：packages/fly_ruler/python/fly_ruler_std/blocks/actuator/simple.py，仅声明 initial_position 参数，没有读取它来驱动状态；构造 position 时没有初值绑定。新 examples/std/discrete.py 采用手动初始化，并分别检查配置、参数默认值与状态值。文档说明及 docstring 的初始化含义需要与最终裁定同步，保留其他AI的并行修改。
源码复核确认：SimpleActuator将initial_position声明为参数，但position状态没有初值绑定，动力学与约束不读取该参数；expose_params=False时配置值也未进入状态或表达式。VariableView.build对没有默认值的状态填零，不能从同名参数推断初态。Memory.initial_value同样声明为未用于mem初始化的参数。正在与用户讨论应保留显式状态初始化并移除无效初值参数，还是统一提供状态默认值契约；未改实现或扩大架构。
用户要求查看所有Block是否存在同类问题，已扩展只读审计：生产定义库存为std17（含GroundContact内部参数块）及官方模型16个，另核查建模脚手架1个；示例/测试演示定义分开，不以简单未引用计数判定参数无效。gpt-6-luna分别调查std、quad/GTM、F16/eVTOL，协调者汇总；不修改用户源码。cache-off实测SimpleActuator配置初值0.4时两种expose_params分支均x.build=[0]、输出[0]；expose_params=True时把initial_position参数改0.9后xdot与y不变。

## 历史进展

关联 IM-24，属于现行公开配置职责的真实待裁定问题，不在本轮重新重构 core 的范围内。
