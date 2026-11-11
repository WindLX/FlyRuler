---
id: IM-86
kind: fact
group: core
title: 编译产物采用v2模型分组与schema7闭合清单
source: packages/fly_ruler/python/fly_ruler_core/artifacts/manifest.py; packages/fly_ruler/python/fly_ruler_core/artifacts/codec.py; packages/fly_ruler/python/fly_ruler_core/artifacts/publication.py; packages/fly_ruler/tests/core/test_program_pipeline.py; docs/dev/components/core/11-artifact-lifecycle.md
source_kind: 实测
verification: verified
---

## 事实陈述

当前清单采用schema_version=7、layout_version=2；公共保存种类为model-program、target-program和source-project。artifacts统一解释描述、文件角色、闭包与缓存发布；codec恢复模型/目标事实，runtime.bind独立绑定已生成目标。显式OperationContext.store决定缓存位置，省略时Artifact持有临时lease；保存物可在移除原Store后搬迁恢复。纯JSONreader不导入数值或Rust；read_target不导入runtime或生成器。codegen只写ArtifactDraft，不拥有Store、缓存或提交，不支持旧公共Compiler/CompilerSpec或旧清单兼容加载。
