---
id: IM-41
kind: work
group: docs
title: 把docs工具链规范化为uv与deno项目
status: done
completion_note: docs 独立 uv/deno/pnpm 工具链与 CLI 已完成；新的接口、示例和内容欠账分别由 IM-31/24/51 接续。
completion_evidence: 已核对 docs/pyproject.toml、deno.jsonc、src/fly_ruler_docs/cli.py、justfile 与文档 CI；原事项进展保留已通过的工具链检查、构建与漂移证据。2026-10-02 的 API/示例变化不冒充原事项未实施，当前全站复验仍由本轮 IM-31/24/51 管理。
parent: IM-9
---

## 目标

把文档站的工具与脚本按 uv / deno / pnpm 项目规范重新组织：Python 工具收进独立项目 `docs/src/fly_ruler_docs`，对外只暴露 `fr-docs` 一个入口；Deno 门禁脚本留在 `docs/scripts/` 并纳入格式化、lint 与类型检查；删掉基线豁免与永不执行的测试；统一格式化权威；环境缺失时显式失败；重写 `docs/justfile` 与 CI 接线；同步 `docs/AGENTS.md`、根 `CONTRIBUTING.md` 和相关页面。

## 验收

- `docs/` 成为自洽的 uv + deno + pnpm 项目：`uv sync` 成功，`uv run fr-docs --help` 列出 `gen-api`、`check-api`、`check-docstrings`、`api-drift`、`snippets` 五个子命令。
- `cd docs && just check` 与 `just test` 全绿，且根 `just check-docs`、`just test-docs` 转调正常。
- 旧脚本名、两个基线文件与 `--update-baseline` 机制不再存在于代码与正式文档中。
- `docs/scripts/` 三个 TS 门禁通过 `deno fmt --check`、`deno task lint`、`deno task check`；缺构建产物或缺浏览器时 `check_diagrams.ts` 退出码 2。
- `docs/deno.lock` 不绑定 npm 镜像；`docs/pnpm-lock.yaml`、`docs/uv.lock` 一致可复现。
- `.github/workflows/docs.yml` 在 `docs/**`、`packages/**`、`models/**` 变化时跑 `just check`（不装浏览器）。
- `just api` 重新生成 `docs/api/` 后 `just api-drift` 退出码 0；并发写入者的 core API 源文件与页面不被手工改写。

## 当前下一步

工具链事项已结账；本轮仅修复API展示、内容和示例的适用验证，不重复迁移uv/deno项目。

## 进展

- 2026-10-02：docs 工具链重构落地：Python 工具收进 docs/src/fly_ruler_docs（fr-docs 五子命令），三条门禁脚本纳入 deno fmt/lint/check，删除基线豁免与永不执行的测试；cd docs && just check 与 just test 全绿，根 just test-docs 与 just check-docs 均 exit 0；just api 重生成 92 页后 just api-drift exit 0；docs/deno.lock 回到纯 JSR（44 行，不绑镜像）；check_diagrams.ts 缺环境退出码 2；新增 .github/workflows/docs.yml（不装浏览器）。遗留：packages/fly_ruler/tests/core/test_example_catalog.py 已改指新包（原 docs/scripts 路径失效），但其断言仍因 fly_ruler_core.api.shape 四个 HEAD 起就未登记的公开名 + 并发写入者新增的 infer_sequence_dim 而失败，属既有缺口不在本次范围。
- 2026-10-02：修掉用户报的「站点掉样式」：长时间运行的 vitepress preview 会缓存启动时的 dist 文件表，重新 build 后 assets 换哈希，旧 HTML 仍引用已删除的 CSS（/assets/style.*.css 404）。结束旧进程重启预览后 CSS/KaTeX/关键页面全部 200，截图确认主题恢复正常；并补 docs/guide/components/docs.md 排障表一行、更正 config.mts 注释里的旧脚本名。教训：每次 just build 后必须重启 just preview（或改用 just dev）。
- 2026-10-02：收敛 docs/justfile：可见命令定为 8 个（setup/fmt/api/dev/preview/check/test/pre-commit），细粒度门禁转 _ 前缀私有 recipe（_build/_links/_prose/_diagrams/_snippets/_api/_docstrings/_report/_drift）；preview 依赖 _build、test 用依赖串联。新增 docs/README.md（维护者向，srcExclude + skippedPages 均排除，不进站点），同步 AGENTS.md、CONTRIBUTING.md 与四页正文。根 justfile 收敛另立 IM-42。
- 2026-10-02：docs/justfile 命令收敛交付：8 个可见命令（setup/fmt/api/dev/preview/check/test/pre-commit）+ 9 个 _ 前缀私有单项入口；preview 依赖 _build，test 依赖 check+_diagrams+_snippets+_drift，pre-commit 依赖 test。新增 docs/README.md（107 行，维护者向，不进站点），config.mts 的 srcExclude 与 check_links.ts 的 skippedPages 都排除它。同步 5 个页面（guide/components/docs.md、guide/installation.md、dev/components/docs.md、dev/components/core.md、dev/index.md）的 recipe 名，并把门禁脚本里提示文案的 just build 改为 just _build（check_links.ts:13/70/91、check_diagrams.ts:9/248）。cd docs && just check 与 just test 全绿（链接 125 页、正文 32 页、缺口 0、问题 0、图示 14 页、示例 2/2、漂移 0）。
