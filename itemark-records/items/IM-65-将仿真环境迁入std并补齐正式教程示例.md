---
id: IM-65
kind: work
group: std
title: 将仿真环境迁入std并补齐正式教程示例
status: in_progress
completion_note: ''
completion_evidence: ''
---

## 目标

将fly_ruler_rl.envs迁入fly_ruler_std.runtime.env，作为标准库正式功能入口，迁移仓内调用并删除旧入口；提供公开State、单环境和向量环境，JAX为可选依赖。同步API参考、渐进式教程和统一示例池。

## 验收

标准入口显式__all__，内部实现不额外暴露；无JAX时可导入env并运行NumPy/CasADi-native，JAX实际使用入口给出明确安装错误；reset使用声明默认初态并接受显式覆盖，三后端单环境及JAX/native批量、jit/vmap/custom_data和生命周期回归通过；RL strict及算法回归通过。可执行示例包含混合状态、三后端/向量用法，教程分段引用真实教学源；自动API、覆盖目录、链接、docstrings、docs build/漂移及隔离wheel安装验证通过。保留用户并行修改，不更改版本或发布。

## 当前下一步

按互斥文件组迁移实现、补示例与正文；协调者完成账务、依赖/公开面核查、统一API生成与验收。

## 进展

2026-10-03：用户明确要求envs迁入std runtime/env并增加导出、API、渐进教程和example。现行八个公开对象来自RL envs入口；base/JAX模块导入时加载JAX，reset零填充未消费模型状态默认，需要与标准库可选依赖和现行初态契约对齐。EnvSpec/reward/done/rollout等算法契约继续保留RL，不扩大迁移范围。
- 2026-10-03：已关闭并归档32个完成事项，IM-65为新独立事项。环境源码、RL调用迁移、统一示例与渐进教程按互斥文件组并行实现；协调者同步两包AGENTS职责事实，并将发行验收扩展为无RL/无JAX时导入std.env及NumPy环境真实reset/step对照。正式源码未完成前不宣称迁移验收通过。

## 历史进展
