# docs 实现：站点结构、工具链与门禁

`docs/` 既是独立的 VitePress 工程，也是文档门禁的所在地，整体按独立项目组织：Python 工具收在 `docs/src/fly_ruler_docs/`，对外只有 `fr-docs` 一个命令；Deno 与 TypeScript 门禁留在 `docs/scripts/`；站点内容、构建与内容格式化交给 pnpm。这页说明页面怎么组织、工具怎么分层、改一处要动哪些文件、跑哪些验证。使用方式见 [docs 组件](../../guide/components/docs.md)。

## 架构原理

```mermaid
flowchart LR
    sources["docs/guide/、docs/dev/、docs/api/<br/>packages/fly_ruler/examples/"] --> site["VitePress + config.mts<br/>KaTeX 与 Mermaid"]
    site --> dist["docs/.vitepress/dist"]
    dist --> tsgate["scripts/check_links.ts<br/>check_prose.ts、check_diagrams.ts"]
    sources --> tools["fr-docs<br/>gen-api、check-api、api-drift<br/>check-docstrings、snippets"]
    tsgate --> entry["cd docs && just check / just test"]
    tools --> entry
```

内容分四块：`docs/guide/` 是用户手册，`docs/dev/` 是开发者手册，`docs/api/` 是由生成器写入的公共 API 参考，core/std 教学脚本保存在 `packages/fly_ruler/examples/`。页面不复制教学代码，而是用 `<<< @/../packages/fly_ruler/examples/mainline/hybrid_system.py#plant` 这类写法引入包内的 region，片段源与文档共用同一份代码。

`docs/.vitepress/config.mts` 是站点的唯一登记处：它设定标题、语言、导航与侧边栏，接上 KaTeX 公式与把 `mermaid` 围栏替换成 `Mermaid` 组件的 Markdown 插件，并用 `srcExclude` 排除 `docs/AGENTS.md`。`docs/api/` 的侧边栏由 `apiSidebar()` 与 `apiSidebarItems()` 按目录自动生成，其余页面必须在配置里逐条登记，路由与 Markdown 文件路径一致。构建产物是 `docs/.vitepress/dist`。

主题在 `docs/.vitepress/theme/`：`index.ts` 继承默认主题并全局注册 `Mermaid` 组件；`components/Mermaid.vue` 解出 base64 后的图源码，调用 `mermaid.render` 写入容器，渲染失败时输出 `<pre class="flyruler-mermaid-source">` 作为回退块；`style.css` 覆盖图内节点行高，让 Mermaid 的度量与 VitePress 的正文行高对齐，避免标签最后一行被节点边框裁掉。

工具分成两半。Deno 一半读构建产物：`docs/scripts/check_links.ts` 校验链接、锚点、片段源、资源与页面登记，`check_prose.ts` 校验中文正文，`check_diagrams.ts` 用 Chromium 量 Mermaid 标签是否被裁剪。Python 一半读包源码与正式页面引用的包内教学脚本；core/std 页面片段与可运行示例统一来自 `packages/fly_ruler/examples/`，由包内 `test-examples` 负责回归。`fr-docs` 的检查子命令按职责分层：

- `cli.py` 只解析参数、调用对应入口、把 `ToolUnavailableError` 转成退出码 2；`errors.py` 定义该异常。
- `paths.py` 集中所有相对路径与 runtime 解释器定位，`site.py` 是唯一的 prettier 调用点，两者被其余模块共用。
- `reference/` 分成 `packages.py`（八个包的源码根）、`public_surface.py`（公开面判据与页面路径）、`doc_models.py`（docstring 小节解析）、`generate.py`（写页面）、`check_api_docs.py`（参考覆盖面的 docstring 门禁）与 `drift.py`（重新生成后逐字节比较）。
- `policy/` 放 `style_rules.py`（规则与风格问题判定）与 `check_docstrings.py`（扫全仓 `.py`/`.pyi`）。
- `runtime/snippets.py` 是正式页面引用的包内教学脚本执行入口；core/std 包内示例由 `cd packages/fly_ruler && just test-examples` 验证。

API 参考覆盖八个 Python 包：`fly_ruler_core`、`fly_ruler_std`、`fr_quad`、`fr_gtm`、`fr_f16`、`fr_evtol`、`fly_ruler_proto_python` 与 `fly_stick`，各自的源码搜索根写在 `docs/src/fly_ruler_docs/reference/packages.py` 的 `PACKAGES` 里。Plot 的脚本契约由 `scripts/generate_plot_api.ts` 使用 TypeScript AST 与 JSDoc 生成到 `api/plot/index.md`，入口是 `PlotScript`、`PlotContext`、`PlotView` 及默认点数常量，并沿类型引用和继承收录依赖。`just api` 同时生成 Python 与 Plot 参考，`just _drift` 将两者与当前源码比较；Graph 的 Python 接口由 std 参考中的 `runtime/graph` 页面收录；Graph CLI/HTTP 和 docs 的工程命令在各自开发者手册说明。

## 公开接口

| 命令 | 作用 | 覆盖范围 |
| --- | --- | --- |
| `cd docs && just setup` | 安装站点与工具依赖 | `CI=true pnpm install --frozen-lockfile` 与 `uv sync` |
| `cd docs && just fmt` | 格式化内容与代码 | `pnpm run format`、`deno task fmt`、`uv run ruff format src` |
| `cd docs && just dev` | 起本地开发服务器 | `pnpm docs:dev` |
| `cd docs && just _build` | 生成生产构建 | `pnpm docs:build`，产物在 `docs/.vitepress/dist` |
| `cd docs && just preview` | 预览构建结果 | `pnpm docs:preview` |
| `cd docs && just api` | 从 Python docstring 与 Plot TypeScript AST/JSDoc 生成 API 参考 | `fr-docs gen-api`，生成器内部用同一 prettier 入口格式化 |
| `cd docs && just _drift` | 校验生成页与源码同步 | `fr-docs api-drift`，临时目录内重新生成后逐字节比较，不改 `docs/api/` |
| `cd docs && just check` | 无浏览器门禁 | `_build`、`pnpm run format:check`、`deno fmt --check`、`deno task lint`、`deno task check`、`ruff check`、`ruff format --check`、`mypy`、`_links`、`_prose`、`_api`、`_docstrings` |
| `cd docs && just test` | 完整文档门禁 | `check`、`_diagrams`、`_snippets`、`_drift`；core/std 示例另由包内 `test-examples` 覆盖 |
| `cd docs && just pre-commit` | 交付前入口 | `check`、`test` |
| `cd docs && just _links` | 查链接、锚点、片段源与页面登记 | `deno task test-links`，需先 `just _build` |
| `cd docs && just _prose` | 查中文正文 | `deno task test-prose` |
| `cd docs && just _diagrams` | 查 Mermaid 渲染 | `deno task test-diagrams`，需先 `just _build`，需要 Chromium |
| `cd docs && just _snippets` | 执行正式页面引用的包内教学脚本 | `fr-docs snippets` |
| `cd docs && just _api` | 查 API 参考的 docstring 完整度 | `fr-docs check-api` |
| `cd docs && just _docstrings` | 查全仓 docstring 风格 | `fr-docs check-docstrings` |
| `cd docs && just _report` | 只报告不失败 | 对应子命令加 `--report` |
| 主仓根 `just check-docs`、`just test-docs` | 主仓聚合入口 | 分别转调 `cd docs && just check` 与 `cd docs && just test` |

表中 `_` 前缀的命令是私有 recipe，不在 `just --list` 里，供单项排障单独调用。

`fr-docs` 的五个子命令是唯一入口，不直接调用包内模块：

| 子命令 | 作用 | 关键参数 |
| --- | --- | --- |
| `fr-docs gen-api` | 生成 `docs/api/` | `--output PATH` 换输出目录，`--no-format` 跳过 prettier |
| `fr-docs check-api` | 检查参考覆盖面的 docstring 缺口 | `--report` 只报告 |
| `fr-docs check-docstrings` | 检查全仓 docstring 风格 | `--report` 只报告 |
| `fr-docs api-drift` | 比较签入的参考与当前源码 | 无 |
| `fr-docs snippets` | 执行正式页面引用的包内教学脚本 | 可选 pattern 过滤；core/std 源码见 `packages/fly_ruler/examples/` |

门禁没有豁免清单：两条 docstring 门禁逐条报告缺失的摘要、`Args:`、`Returns:` 等小节，发现任何一条就以退出码 1 结束，`--report` 只打印不判失败。`check_diagrams.ts` 缺构建产物或缺浏览器时按环境缺失处理，打印原因并以退出码 2 结束，因此不会再出现「跳过校验却看起来通过」。

## 扩展点

| 改动目标与源码位置 | 首先验证 |
| --- | --- |
| **新增或修改一页**：`docs/guide/`、`docs/dev/` 与 `docs/.vitepress/config.mts` | `cd docs && just _build && just _links`、`cd docs && just _prose` |
| **改导航、侧边栏或 Markdown 插件**：`docs/.vitepress/config.mts` | `cd docs && just _build`，公式、代码块语言与命令要过 production build |
| **改主题、`Mermaid` 组件或样式**：`docs/.vitepress/theme/` | `cd docs && just _build && just _diagrams` |
| **修改 core/std 教学脚本或片段**：`packages/fly_ruler/examples/` | `cd packages/fly_ruler && just test-examples`；主线可用 `--backend all --output <目录>`，std workflow 用 `--output <目录>` |
| **改链接、正文或图示门禁**：`docs/scripts/check_links.ts`、`check_prose.ts`、`check_diagrams.ts` | `cd docs && just _links`、`just _prose`、`just _diagrams`；脚本改动先过 `deno task lint` 与 `deno task check` |
| **改 API 参考生成器**：`docs/src/fly_ruler_docs/reference/generate.py` | `cd docs && just api`，再 `cd docs && just _drift` |
| **改 docstring 规则**：`docs/src/fly_ruler_docs/policy/style_rules.py`、`check_docstrings.py`、`reference/check_api_docs.py` | `cd docs && just _api`、`just _docstrings`，必要时加 `--report` |
| **改参考覆盖范围**：`docs/src/fly_ruler_docs/reference/packages.py` 的 `PACKAGES` 与 `public_surface.py` | `cd docs && just api && just _drift`，确认页面增减符合预期 |
| **新增工具子命令**：`docs/src/fly_ruler_docs/cli.py` | `cd docs && uv run fr-docs --help`，再跑 `just check` |
| **新增门禁或入口**：`docs/justfile`、`docs/deno.jsonc`，以及在根 `justfile` 接上 `check-docs` 与 `test-docs` | 主仓根 `just check-docs`、`just test-docs` |

改 Python API 参考的覆盖范围时先动 `PACKAGES`，Plot 的入口集合在 `scripts/generate_plot_api.ts`，再跑 `just api` 与 `just _drift`；新增页面时先登记 `docs/.vitepress/config.mts`，再跑链接门禁确认没有孤儿页。

## 验证

| 命令 | 覆盖范围 |
| --- | --- |
| `cd docs && just check` | 构建、格式、Deno lint/类型、ruff、mypy、链接、正文、两条 docstring 门禁 |
| `cd docs && just test` | `check` 加图示、教学脚本执行与参考漂移 |
| `cd docs && just _drift` | 重新生成 `docs/api/` 并与签入版本逐字节比较 |
| `cd docs && just pre-commit` | `check` 与 `test` 串联 |
| 主仓根 `just check-docs` | 转调 `cd docs && just check` |
| 主仓根 `just test-docs` | 转调 `cd docs && just test` |
| `.github/workflows/check-workspace.yml` | 文档改动时在远程跑格式检查与生产构建；完整内容、API 漂移、教学脚本和图示回归在本地完成 |

`just check` 不依赖浏览器，`just test` 才跑图示门禁，远程只执行格式检查与生产构建，因此完整文档验收在本地装有 Chromium 的机器上执行；缺浏览器时 `just _diagrams` 以退出码 2 报环境缺失，不会被误读成通过。链接与图示门禁都读 `docs/.vitepress/dist`，缺产物时报「找不到构建产物 dist/，请先执行 `just _build`」。`check_prose.ts` 只扫 `docs/guide/`、`docs/dev/` 与首页，`docs/api/` 的生成内容不参与；`fr-docs check-docstrings`（`docs/src/fly_ruler_docs/policy/check_docstrings.py`）扫全仓 `.py` 与 `.pyi`，跳过虚拟环境、缓存与构建目录。

## 相关页面

- [docs 组件](../../guide/components/docs.md)：安装、使用范式与排障
- [core 实现](core.md)：声明、编译与后端的落点
- [API 参考](../../api/index.md)：公开签名
- [开发者手册](../index.md)：分层与验证入口
- [安装与开发环境](../../guide/installation.md)：本地环境与文档站依赖
