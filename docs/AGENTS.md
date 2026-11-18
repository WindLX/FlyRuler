# FlyRuler 文档工程

FlyRuler 的 VitePress 文档站，维护用户指南、开发架构和公共 API 文档。

## 事实源与入口

- **约定**：命令以 `just --list` 为准；安装依赖 `just setup`，本地开发 `just dev`，格式化 `just fmt`，站点与包资源构建 `just build`，无浏览器门禁 `just check`，完整门禁 `just test`，交付 `just pre-commit`。
- **约定**：本站是独立的 uv + deno + pnpm 项目：Python 工具用 `uv run fr-docs-dev <子命令>`，Deno 门禁用 `deno task`，站点内容与 npm 依赖用 `pnpm`。
- **约定**：文档描述当前实现；代码和配置是实现事实源，历史过程不作为兼容说明。
- **约定**：`graph`、`plot`、`docs` 等组件各两页：用户手册写用途、安装、使用范式、示例与排障，开发者手册写架构原理、公开接口、扩展点与验证，两页互链。`core`、`std`、`quad`、`gtm`、`f16`、`evtol`、`fly_stick`、`fly_ruler_proto` 用「概览页 + 分章」：用户侧是渐进式教程（最小可运行 → 常用选项 → 边界与常见坑 → 这一章用到的 API），开发侧是架构与实现剖析（这层做什么 → 关键数据结构与不变量 → 改这里的连带影响 → 怎么验证）；`quad`、`f16`、`gtm`、`fly_stick`、`fly_ruler_proto` 的章节正文事实源分别在 `../models/fr_quad/docs/`、`../models/fr_f16/docs/`、`../models/fr_gtm/docs/`、`../packages/fly_stick/docs/` 与 `../packages/fly_ruler_proto/docs/`，其余章节直接写在本站。
- **约定**：侧边栏把基础设施（core、std、graph、plot、proto、fly_stick、docs）与飞行器模型（quad、gtm、f16、evtol）分成「组件」和「模型」两组，新增页按同一分组登记。
- **约定**：术语先在中立位置定义，新术语写入 `guide/glossary.md`，项目级术语同时在 Itemark 登记 `term` 记录。
- `.vitepress/config.mts` —— 页面路由与侧边栏登记
- `guide/`、`examples/` —— 用户手册与任务示例索引：安装、快速上手、渐进实作、概念、运行设施与组件用法
- `dev/` —— 开发者手册：分层、组件实现、扩展方式与验证入口
- `api/` —— 模块参考由 `just api` 从源码 docstring 生成，入口 `index.md` 是人工导航；`just _drift`（或含它的 `just test`）临时生成并比较模块页，不修改本目录
- `../packages/fly_ruler/examples/` —— core/std 教学与验证源，页面使用 `<<< @/../packages/fly_ruler/examples/…` 引用同一文件
- `scripts/` —— Deno 门禁脚本：检查链接、正文与图示
- `src/fly_ruler_docs_tools/` —— Python 工具包，入口 `fr-docs-dev`：`gen-api` 生成参考、`check-api` 检查参考覆盖面的 docstring、`check-docstrings` 检查全仓风格、`api-drift` 比较签入的生成结果、`snippets` 执行示例
- `pyproject.toml` / `uv.lock` —— Python 工具的独立项目与锁文件，依赖用 `uv sync` 安装
- `deno.jsonc` —— 门禁脚本的 Deno 配置：格式化、lint、类型检查与 task 定义
- `README.md` —— 维护者说明：目录结构、日常命令、门禁与退出码、写页流程与排障；与 `AGENTS.md` 一样不进站点

## 本目录特有边界

- **必须**：新增页面在 `.vitepress/config.mts` 登记，路由与 Markdown 文件路径一致。
- **必须**：Markdown 段落写成单行，不按显示宽度手工折行；换行与空格样式交给 prettier（`--prose-wrap never`）统一，中英文之间只留一个空格、全角标点两侧不留空格。
- **禁止**：文档保留已删除组件、旧路径或 GTM `Airframe` 结构；示例使用完整 FlyRuler path 和当前 runtime API。
- **禁止**：手工编辑 `api/` 下由 `just api` 生成的页面；参考内容改动从源码 docstring 或生成脚本入手。
- **禁止**：正式正文写入文档完成状态、工作进度、内部任务记录（itemark 编号）、测试与验证进度或「尚未验证」这类免责说明，这类信息归 `itemark-records/`。
