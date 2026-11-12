---
id: IM-281
kind: work
group: core
title: 为effects声明补齐元数据并贯通描述与记录
status: todo
completion_note: ''
completion_evidence: ''
---

## 目标

让effects诊断量能够像其他声明一样携带单位、说明和清晰的形状/类型元数据，并贯通IR、模型描述、保存恢复和记录回读。保持诊断观察通道的角色，不把元数据功能变成状态、参数或新的数学连接端口。

## 验收

Block、System和嵌套System均能声明并读取完整公共路径、unit、description、shape和dtype；系统级synthetic Block不泄漏为公共身份；保存、恢复、缓存命中及Record/Loader回读保留元数据；数值求值和观察通道语义不变；多次声明、重复名称与非法元数据有明确错误行为；既有批量effects调用继续可用。只增加真实声明、数值、保存恢复与记录行为验收，不检查配置文本。

## 当前下一步

待功能实施授权后定稿单项与批量声明接口；优先修复IM-280，再贯通元数据。

## 进展

## 历史进展

## 接口候选

优先讨论单项 fr.effect(name, value, *, unit="", description="", dim=None, dtype=None)，与已有批量 fr.effects(**items) 共用一条登记路径。dim/dtype默认从表达式推断，显式提供时定义一致性检查，不仅覆盖标签；批量调用继续用于无额外元数据的快捷声明。名称、返回值及显式字段约束在实施前定稿，此处不发布正式API或添加实现。

## 依赖与范围

先处理 [[IM-280]] 的effects ABI与目标身份正确性，防止将错误槽位贯通到更多元数据消费者。与 [[IM-76]] 临时诊断探针分开：本事项针对模型正式声明的持久诊断元数据。由上游core实施，记录回读的必要联动属于同一功能；本轮仅登记。
