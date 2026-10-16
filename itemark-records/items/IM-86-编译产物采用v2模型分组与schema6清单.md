---
id: IM-86
kind: fact
group: core
title: 编译产物采用v2模型分组与schema6清单
source: packages/fly_ruler/python/fly_ruler_core/artifacts/store.py；packages/fly_ruler/python/fly_ruler_core/codegen/casadi/persistence.py；packages/fly_ruler/graph/server/data.ts；packages/fly_ruler/tests/core/test_artifact_layout_v2.py；docs/dev/components/core/11-artifact-lifecycle.md
source_kind: 实测
verification: verified
---

## 事实陈述

当前编译产物采用 `<root>/v2/<模型分组>/<kind>/<完整内容键>/` 的阶段并列布局；清单声明 schema_version=6、layout_version=2，包含 kind、key、metadata、dependencies 与 files。依赖由相对 manifest 引用表达，文件角色记录相对路径、长度和校验和。core 与 Graph 只接受当前清单，旧缓存及旧归档须从模型声明重新编译，不提供旧布局迁移或兼容加载。CasADi 恢复只读取共享函数图。convert 与 CasADi 工程导出沿用来源模型分组；新归档可以保存、搬迁并在新进程加载。
