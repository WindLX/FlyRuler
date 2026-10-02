---
id: IM-18
kind: work
group: docs
title: 重写 std 组件文档与导出面注释
status: in_progress
completion_note: ''
completion_evidence: ''
parent: IM-9
---

## 目标

写 `docs/guide/components/std.md` 与 `docs/dev/components/std.md` 正文；重写 `fly_ruler_std` 全部导出面的中文注释，覆盖 15 个标准块、`libs` 工程函数命名空间与 `runtime` 的配平、线性化、仿真循环与记录回读；补齐状态空间、配平、线性化、循环与记录四类示例。

## 验收

std 的两页正文覆盖八个规定节；`just report-api` 中 std 的缺口清零；示例脚本经 `just test-snippets` 实际运行通过；`just api-drift` 通过；用户逐项确认。

## 当前下一步

等待用户逐项确认 std 两个页面、API 参考与导出面注释；确认后标记完成。

## 进展

- 2026-10-01：std 两页正文完成：guide 页八节（用途/安装/使用范式/示例/排障/相关页面）配 docs/examples/std_workflow.py 的 8 个区域片段，dev 页架构原理（含分层 mermaid）、公开接口、扩展点、验证。
- 2026-10-01：fly_ruler_std 注释中文化：blocks 19 文件（71 缺口）、libs 8 文件（54 缺口）、runtime 19 文件（48 缺口）全部清零，另补译 7 个私有成员 docstring；just check-python-std 通过，test-python-std 190 passed；46 个 .py 的 AST 等价核对非注释差异 0。
- 2026-10-01：基线清零：api_docs_baseline.txt 173 → 0（仅头注释，删除 173 行、无新增）；docstring_style_baseline.txt 保持 2 处（plot/generate_test_data.py 与 fly_ruler_proto/update_version.py 的 Usage: 段落，属 IM-20/IM-21 范围）。
- 2026-10-01：门禁与预览（在最后编辑之后重跑）：just test 全绿（123 页链接、32 页散文、7 页图无裁剪、示例 2/2、API 与风格门禁 0 新增）；just api-drift 无 git 变更；预览 http://127.0.0.1:5317（后台任务 bash-1148），std 两页与 core 页均 200，扩展点表已由三列改为两列以消除窄列竖排。
- 2026-10-02：当前std正文已同步入口、rotation类方法及core目标编译接口，教学源迁至packages/fly_ruler/examples/std/workflow.py；两份正式引用脚本实际执行通过，core/std完整826通过/4跳过，std类型检查通过。保留用户逐项文档审阅条件。
