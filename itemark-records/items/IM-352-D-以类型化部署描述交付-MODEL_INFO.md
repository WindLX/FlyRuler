---
id: IM-352
kind: work
group: core
title: D：以类型化部署描述交付 MODEL_INFO
status: todo
completion_note: ''
completion_evidence: ''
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

用 tests/core/test_program_pipeline.py、test_model_facts.py 的对照验证读写投影；随公开返回类型更新静态签名验收，不能只改 typing 断言。

## 进展

## 历史进展
