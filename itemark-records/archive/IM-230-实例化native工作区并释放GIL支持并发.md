---
id: IM-230
kind: work
group: core
title: 实例化native工作区并释放GIL支持并发
status: done
completion_note: 实例间并行/实例内串行、共享只读资源、局部GIL释放与RAII工作区已交付；同步核真实重叠32项、资源矩阵39项、flow16项、独立ABI4项及浮点环境/catalog24项通过，显式native示例与四组根静态门禁通过。user/dev/API/example及七轮性能系列已同步。按用户授权本地提交；不推送或发布。
completion_evidence: packages/fly_ruler/tests/core/test_native_concurrency.py；packages/fly_ruler/benchmarks/compilation/2026-11-01-native-concurrency.json；docs/guide/components/core/05-codegen.md；docs/dev/components/core/09-backend-lowering.md；docs/api/core/runtime/index.md；/tmp/fr-concurrency-checks.log、fr-concurrency-accepted.log、fr-concurrency-denormal.log、fr-concurrency-native-example.log。
---

## 目标

native共享代码和只读资源，每个模型加载创建独立运行上下文；实例间并行、实例内串行。纯计算释放GIL，生命周期与模型绑定。保留旧归档加载契约。

## 验收

真实重叠与同实例串行回归，scalar/batch及两种资源模式、保存加载和生命周期验证；性能原始系列、user/dev/API/example及相关门禁。不改fr_flexop；按用户授权仅提交本轮改动到main，不推送或发布。

## 当前下一步

本轮实现及Linux本机验收完成，用户已授权将native实例并发相关实现、测试、性能系列、三层文档、example和本记录提交到main；交付见本记录所在提交。不推送或发布。未执行Windows/macOS工具链或PX4实机构建。旧产物保留旧契约，需重新编译才获得实例并发能力。

## 进展

- 2026-11-01：实例工作区、RAII memory slot、只读资源共享、实例锁及GIL计算边界已实现。同步C++核配实际wrapper证明五入口、scalar和OpenMP batch的跨实例重叠/同实例串行；共享资源地址、输出与销毁隔离加真实artifact多次加载共32项通过。39项资源/矩阵回归通过，flow过时模块级结构断言已同步后16项通过。根四组静态门禁/API漂移通过；教学59通过/3显式平台跳过。真实8192元素×24层sin核七轮最终中位数：串行117.95ms、同实例线程122.08ms、独立实例线程59.08ms，原始系列随基准保存，未将局部吞吐外推到任意模型。
显式native教学示例（含新双实例片段）运行通过；扩展独立ABI四项通过。最终wrapper去除模块全局工作区及atexit清理，资源创建器只捕获共享常量；OpenMP team显式绑定实例池大小。旧flow模板结构断言同步为实例成员。最后代码格式整理后的并发32项再次通过。
