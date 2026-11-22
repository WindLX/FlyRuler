---
id: IM-352
kind: work
group: core
title: D：以类型化部署描述交付 MODEL_INFO
status: done
completion_note: ArtifactReader.describe() 按角色返回只读 DeploymentDescription；模型、目标和独立工程共用 to_json() 文件投影，内部索引与公开查询分离。核心示例、类型与行为验收及文档已迁移。
completion_evidence: tests/core/test_program_pipeline.py、test_model_facts.py：布局/单位/完整初值与运行缓冲一致、嵌套映射与数组不可写、描述损坏与无关源码损坏分别处理，外置非有限数组不转为 null。test_operator_call.py、test_cpp_model_contract.py、test_source_project.py：区分生成和运行算子，真实 CMake/PX4 宿主检查程序对照工程身份、入口与构建目标。管线、工程、模型、effects、C++、索引及算子组 95 项通过后缓存键用例受并发源码改动干扰；冻结源码重跑该用例及剩余 31 项全部通过。收紧环境段后定向 11 项通过，非有限值修正后 2 项通过。core Ruff/mypy、API 漂移、生产站点构建、链接及正文通过。
parent: IM-348
depends_on:
- IM-351
---

## 目标

在 artifacts/description.py 定义公开只读 DeploymentDescription，由 artifacts 导出；将 reader.describe() 切换为该对象。独立 JSON 输出与工程 flyruler_model.json 使用同一投影；把核心使用方从 reader/Artifact.metadata 的字典访问迁出。

设计：docs/dev/components/core/20-artifact-contracts.md。

## 验收

- 从磁盘读取描述可直接取得 settings.dt、路径、单位、形状、初值；x/xd/p 初始向量与实际运行缓冲一致。纯模型没有执行入口，已生成目标保留真实 observe/flow 能力。
- 部署描述的 JSON 可由非 Python 消费者按现行字段读取；C++ 工程 JSON 的身份、入口与 C++ 元数据一致，生成与运行两种算子要求不混用。
- 无关源码文件损坏时 describe 仍可用，损坏描述自身时失败；轻读不绑定数值后端。只读描述不把可写嵌套容器泄漏给别的消费者。

## 当前下一步

将类型化 describe() 与 to_json() 交接给 [[IM-353]] 的跨仓消费方。

## 进展

## 历史进展
