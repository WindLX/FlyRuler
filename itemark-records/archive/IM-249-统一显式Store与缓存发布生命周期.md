---
id: IM-249
kind: work
group: core
title: 统一显式Store与缓存发布生命周期
status: done
completion_note: 显式Store与临时owner、三缓存模式、发布/失败恢复及来源不决定写入位置完成。
completion_evidence: /tmp/core-failure-resolution.json；显式Store/readonly/refresh/工程目录身份与warm项目修复已逐失败窄验收通过。
parent: IM-246
depends_on:
- IM-247
- IM-248
---

## 目标

由OperationContext唯一决定缓存根，分离来源依赖和物理位置，保留原子发布、并发与恢复能力。

正式设计：docs/dev/components/core/16-model-artifact-export-design.md。

## 验收

- [x] program和独立保存物来源都服从显式store，输入目录只读仍可导出。
- [x] 输出目录不参与数值身份，搬迁后依赖闭包可用，临时结果生命周期明确。
- [x] 并发同身份发布只出现完整产物；失败保留旧产物，readonly缺失明确报错。
- [x] 现有codegen定位调用通过编排准备闭合工作产物满足，不修改输入、复制算法或保留隐式目录选择。

## 阶段接口与责任

Store lookup/publish与reuse/refresh/readonly；无store使用受结果owner管理的临时工作区，产物仍有身份。

责任：该阶段实现者负责本项代码、直接调用者和窄检查；最终集成者负责跨阶段核对。已获用户实施授权；生产、消费者与验证由本轮指定owner分别负责。

## 下游迁移范围

编译、保存、恢复、native构建与工程导出的缓存调用。

## 当前下一步

本项验收完成；后续实际回归由原owner修复，整体工作以IM-246及最终收口事项为准。

## 进展

已建立范围、依赖和验收契约，未开始实现。
