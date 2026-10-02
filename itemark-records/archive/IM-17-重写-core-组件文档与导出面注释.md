---
id: IM-17
kind: work
group: docs
title: 重写 core 组件文档与导出面注释
status: done
completion_note: core 两个组件页、全部导出面中文注释（含 _core.pyi 与 Rust rustdoc）与四条门禁基线交付，用户确认整体质量
completion_evidence: 用户回复「我觉得总体挺好的」「api文档还是不错的」；cd docs && just test 全绿、just api-drift 幂等、just check-python-core 通过
parent: IM-9
---

## 目标

写 `docs/guide/components/core.md` 与 `docs/dev/components/core.md` 正文，覆盖用途、安装、使用范式、示例、排障、架构原理、公开接口、扩展点与验证；重写 `fly_ruler_core` 全部导出面的中文注释，包含 Python 声明层、运行期对象、绑定类型存根 `python/fly_ruler_core/_core.pyi` 与 `packages/fly_ruler/rust` 的公开条目。

## 验收

core 的两页正文覆盖八个规定节并链接到 API 参考；`just report-api` 中 core 的缺口清零，`just test-api`、`just test-docstrings`、`just api-drift` 通过；Rust 公开条目有中文 `///` 注释；用户逐项确认。

## 当前下一步

深入的用户手册教程（IM-28）与开发者手册剖析（IM-29）已另立事项；本项不再推进。

## 进展

- 2026-10-01：开始：core 两页正文与 fly_ruler_core 导出面注释重写。
- 2026-10-01：core 正文完成：`docs/guide/components/core.md`（用途 / 安装 / 使用范式 / 示例 / 排障 / 相关页面）与 `docs/dev/components/core.md`（架构原理 / 语义边界 / 公开接口 / 扩展点 / 验证）。侧边栏按用户要求拆为「组件 / 模型」两组。
- 2026-10-01：注释完成：六个子代理分别重写 `fly_ruler_core` 的 api、codegen、runtime、顶层模块与 integrator 注释，`_core.pyi`（30 个 `Py*` 类、229 个非 dunder 成员）与 Rust `ffi/**` 的 rustdoc；core 的 149 条基线缺口清零。
- 2026-10-01：门禁修复：`check_api_docs.py` 跳过无源码位置的合成成员、不再要求 dataclass 类在 docstring 重复 `Args:`；API 生成器补齐表格转义、`(lambda: …)()` 默认值清理、`> [!NOTE]` 空引用行（避免 prettier 把正文并入标题导致 Vue 报未闭合标签）。
- 2026-10-01：读数：`API docstring 门禁通过：新增缺口 0 个（已知待重写 173 个对象）`（基线 322 → 173）、`docstring 风格门禁通过：新增问题 0 处（已知 2 处）`（基线 20 → 2）；`just test` 与 `just api-drift` 通过。
- 2026-10-01：待办：Rust `pub` 条目中仍缺中文 `///` 的 38 处与英文 rustdoc 的翻译由子任务收尾。
- 2026-10-01：Rust rustdoc 完成：`packages/fly_ruler/rust/src/**` 的 `//!` 与 `///` 全部中文化并补齐 38 处缺口，覆盖率 `pub 条目带文档: 327/327`，`cargo check` 通过，diff 只含注释行。
- 2026-10-01：core 行内注释完成：20 个 `.py` 文件的 239 行英文 `#` 注释译为中文，注释内 RST 双反引号 16 → 0；非注释 token 与 AST 与编辑前完全一致。
- 2026-10-01：终检：`just check-python-core`（ruff check + format --check + strict mypy，41 文件）通过；`docs/just test` 全绿（链接 123 页、散文 32 页、图 6 页、示例 1/1、API 门禁 0 新增、风格门禁 0 新增）；`just api-drift` 幂等。预览地址 http://127.0.0.1:5317 。
