---
id: IM-51
kind: work
group: docs
title: 同步core重构后的正文与导出面注释
status: todo
completion_note: ''
completion_evidence: ''
parent: IM-46
---

## 目标

由文档负责 AI 同步 IM-46 重构后的 core 用户/开发者正文、公开入口说明及导出面注释。本工程轮只完成自动参考、接口引用与验证，不代写正文或说明性注释。

## 验收

更新显式 .build/config 关联、fr.targets 与 Compiler 的 compile/convert/export/save/load/inspect、DM/SX/MX/独立批量模型、精简运行包及源码工程布局；文档 build、链接、API 漂移与 docstring 门禁通过。

## 当前下一步

运行 docs 的 fr-docs check-api 获取目前 54 个对象的缺口，优先补齐配置型声明、运行契约、目标与产物说明。核对 guide/dev 的旧 CompilerSpec.backend、load_artifact、codegen spec 与旧源码路径引用；同步 Graph schema-v3/bundle 的既有注释，以及建模 skill 中过时的 codegen 引用。core api/declarations.py、api/shape.py、integrator/tableau.py 的并行既有格式偏差也由其维护者收敛。

## 证据

build/reports/core-refactor/fr-core-docs-api-final.log；自动参考由 docs/src/fly_ruler_docs/reference 生成，普通实现文件不独立出版。目录职责为 api、compiler、codegen、runtime、artifacts、targets，integrator 保留原名且不公开。构建/链接/漂移检查通过；缺失注释未由本工程轮改写。
