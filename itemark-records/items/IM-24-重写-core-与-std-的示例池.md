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

core/std公开面已按用户确认和IM-46接口刷新，覆盖目录登记当前规范路径及类型契约，不把内部实现叶文件当作API。只完成必要调用迁移；首组建模→编译→运行示例仍须明确审阅同意后，才全面重写剩余示例。

## 进展

- 2026-10-02：用户批准本轮接口、示例和构建计划；唯一教学代码池确定为 packages/fly_ruler/examples，保留两份现有文档教学代码，旧包内例子在对应替代审阅通过后重写或删除。
- 2026-10-02：提交 examples/catalog.toml 与 test_example_catalog.py，覆盖实际路径、类成员、运算符和类型契约，并按解析目标归属主题；审阅预览 build/reports/interface-review.md 已提供。现有 docs/examples/hybrid_recording.py、std_workflow.py 均运行通过，原稿和片段位置暂保持，等待目录确认。
2026-10-02：已根据 std 公共入口、rotation类方法、RecordSample与trim类型契约刷新catalog；内部实现叶文件及根聚合导入不再作为std覆盖目标。覆盖与路径校验2 passed，docs教学两脚本通过。
- 2026-10-02：本轮IM-46仅同步新core接口必要调用和引用；全面示例重写及既有首组审阅条件保持。
- 2026-10-02：仅同步已批准core重构涉及的构造、目标、运行描述与产物接口调用；覆盖目录按公开入口重新分类，移除已确认内部对象，登记目标、具名返回及批量模型契约。现有教学内容仅做必要调用迁移，首组审阅及剩余示例重写等待条件保持。
