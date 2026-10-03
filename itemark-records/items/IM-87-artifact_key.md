---
id: IM-87
kind: term
group: core
title: artifact_key
aliases: 产物键、编译产物键
source: python/fly_ruler_core/runtime/model.py:538；python/fly_ruler_core/artifacts/store.py:471-487
---

## 定义

artifact_key 是编译产物中「已发布参数化程序」的内容指纹，等于 `CompiledModel.artifact.key`，随每次 `model.dump()` 写入记录 metadata 的 compiled_model。
它由 `content_key()` 按 schema 化 JSON 的 sha256 与指纹文件内容计算：程序键覆盖 plan_key、backend、backend library 版本、dt、integrator、so3_integrator、prune_unused 与产物文件；plan_key 覆盖 system_key 与编译器指纹；system_key 只覆盖 system_ir。
因此它标识后端/程序级产物，不是 system 目录名：磁盘上它通常出现在 `<system_key>/backends/<backend>/<artifact_key>/` 或 `<system_key>/programs/<backend>/<artifact_key>/` 下。Python/CasADi 键跨机器稳定，native 键含 ABI/平台/工具链指纹，不跨机器。
