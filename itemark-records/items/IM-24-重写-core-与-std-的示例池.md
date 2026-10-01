---
id: IM-24
kind: work
group: docs
title: 重写 core 与 std 的示例池
status: in_progress
completion_note: ''
completion_evidence: ''
parent: IM-9
---

## 目标

按文档标准重写 `packages/fly_ruler/examples/` 下的 core 与 std 示例，使每个示例聚焦一个可迁移的用法，并同步到文档站的 snippet 引用。

## 验收

每个示例有明确主题、可独立运行、使用完整路径与当前 runtime API，并在 `just test-snippets` 或对应示例门禁下通过；文档不重复示例正文。

## 当前下一步

目录及源码核对完成（18主题、1673条主题路径、47条候选）；等待用户确认目录后迁入两份既有教学代码并交首组样例，首组再明确获批才全面替换旧例子。当前未改写、搬迁或删除旧例子；现有 docs 两脚本已通过运行验证。

## 进展

- 2026-10-02：用户批准本轮接口、示例和构建计划；唯一教学代码池确定为 packages/fly_ruler/examples，保留两份现有文档教学代码，旧包内例子在对应替代审阅通过后重写或删除。
- 2026-10-02：提交 examples/catalog.toml 与 test_example_catalog.py，覆盖实际路径、类成员、运算符和类型契约，并按解析目标归属主题；审阅预览 build/reports/interface-review.md 已提供。现有 docs/examples/hybrid_recording.py、std_workflow.py 均运行通过，原稿和片段位置暂保持，等待目录确认。
