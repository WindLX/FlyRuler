# docs 实现：阅读服务、站点结构与维护工具

`docs/` 既是独立的 VitePress 工程，也是文档门禁的所在地，整体按独立项目组织：维护工具收在 `docs/src/fly_ruler_docs_tools/`，通过 `fr-docs-dev` 调用；Deno 与 TypeScript 门禁留在 `docs/scripts/`；站点内容、构建与内容格式化交给 pnpm。这页说明页面怎么组织、工具怎么分层、改一处要动哪些文件、跑哪些验证。使用方式见 [docs 组件](/start/local-docs)。

运行包 `packages/fly_ruler/python/fly_ruler_docs/` 与维护工具分离：`fr-docs` 托管已经构建的静态站点，既不扫描源码，也不执行示例或调用前端工具。两者共用文档内容，不共用运行环境管理。

## 架构原理

```mermaid
flowchart LR
    sources["docs/guide/、docs/examples/、docs/reference/<br/>docs/dev/、docs/api/与教学源"] --> site["VitePress + config.mts<br/>KaTeX 与 Mermaid"]
    site --> dist["docs/.vitepress/dist"]
    dist --> tsgate["scripts/check_links.ts<br/>check_prose.ts、check_diagrams.ts"]
    sources --> tools["fr-docs-dev<br/>gen-api、check-api、api-drift<br/>check-docstrings、snippets"]
    tsgate --> entry["cd docs && just check / just test"]
    tools --> entry
```

内容与教学源分开维护：`docs/start/` 是首课，`docs/guide/` 按任务组织用法，`docs/examples/` 是可复现的案例，`docs/reference/` 收录术语与错误参照，`docs/dev/` 是开发者手册，`docs/api/` 是由生成器写入的公共 API 参考，core/std 教学脚本保存在 `packages/fly_ruler/examples/`。页面不复制教学代码，而是用 `<<< @/../packages/fly_ruler/examples/mainline/hybrid_system.py#plant` 这类写法引入包内的 region，片段源与文档共用同一份代码。

`docs/.vitepress/config.mts` 装配站点配置和 `navigation/` 下的栏目目录：它设定标题、语言、导航与侧边栏，接上 KaTeX 公式与把 `mermaid` 围栏替换成 `Mermaid` 组件的 Markdown 插件，并用 `srcExclude` 排除 `docs/AGENTS.md`。`docs/api/` 的侧边栏由 `apiSidebar()` 与 `apiSidebarItems()` 按目录自动生成，其余正文在所属栏目登记一次，路由与 Markdown 文件路径一致。构建产物是 `docs/.vitepress/dist`。

主题在 `docs/.vitepress/theme/`：`index.ts` 继承默认主题并全局注册 `Mermaid` 组件；`components/Mermaid.vue` 解出 base64 后的图源码，调用 `mermaid.render` 写入容器，渲染失败时输出 `<pre class="flyruler-mermaid-source">` 作为回退块；`style.css` 覆盖图内节点行高，让 Mermaid 的度量与 VitePress 的正文行高对齐，避免标签最后一行被节点边框裁掉。

工具分成两半。Deno 一半读构建产物：`docs/scripts/check_links.ts` 校验链接、锚点、片段源、资源与页面登记，`check_prose.ts` 校验中文正文，`check_diagrams.ts` 用 Chromium 量 Mermaid 标签是否被裁剪。Python 一半读包源码与正式页面引用的包内教学脚本；core/std 页面片段与可运行示例统一来自 `packages/fly_ruler/examples/`，由包内 `test-examples` 负责回归。`fr-docs-dev` 的检查子命令按职责分层：

- `cli.py` 只解析参数、调用对应入口、把 `ToolUnavailableError` 转成退出码 2；`errors.py` 定义该异常。
- `paths.py` 集中所有相对路径与 runtime 解释器定位，`site.py` 是唯一的 prettier 调用点，两者被其余模块共用。
- `reference/` 分成 `packages.py`（公开包的源码根）、`public_surface.py`（公开面判据与页面路径）、`doc_models.py`（docstring 小节解析）、`generate.py`（写页面）、`check_api_docs.py`（参考覆盖面的 docstring 门禁）与 `drift.py`（重新生成后逐字节比较）。
- `policy/` 放 `style_rules.py`（规则与风格问题判定）与 `check_docstrings.py`（扫全仓 `.py`/`.pyi`）。
- `runtime/snippets.py` 是正式页面引用的包内教学脚本执行入口；core/std 包内示例由 `cd packages/fly_ruler && just test-examples` 验证。

## 公开接口

| 命令 | 作用 | 覆盖范围 |
| --- | --- | --- |
| `cd docs && just setup` | 安装站点与工具依赖 | `CI=true pnpm install --frozen-lockfile` 与 `uv sync` |
| `cd docs && just fmt` | 格式化内容与代码 | `pnpm run format`、`deno task fmt`、`uv run ruff format src` |
| `cd docs && just dev` | 起本地开发服务器 | `pnpm docs:dev` |
| `cd docs && just _build` | 生成生产构建 | `pnpm docs:build`，产物在 `docs/.vitepress/dist` |
| `cd docs && just preview` | 预览构建结果 | `pnpm docs:preview` |
| `cd docs && just api` | 从 Python 签名与 docstring 生成 API 参考 | `fr-docs-dev gen-api`，生成器内部用同一 prettier 入口格式化 |
| `cd docs && just _drift` | 校验生成页与源码同步 | `fr-docs-dev api-drift`，临时目录内重新生成后逐字节比较，不改 `docs/api/` |
| `cd docs && just check` | 无浏览器门禁 | `_build`、`pnpm run format:check`、`deno fmt --check`、`deno task lint`、`deno task check`、`ruff check`、`ruff format --check`、`mypy`、`_links`、`_prose`、`_api`、`_docstrings` |
| `cd docs && just test` | 完整文档门禁 | `check`、`_diagrams`、`_snippets`、`_drift`；core/std 示例另由包内 `test-examples` 覆盖 |
| `cd docs && just pre-commit` | 交付前入口 | 完整 `test`（包含 `check`） |
| `cd docs && just _links` | 查链接、锚点、片段源与页面登记 | `deno task test-links`，需先 `just _build` |
| `cd docs && just _prose` | 查中文正文 | `deno task test-prose` |
| `cd docs && just _diagrams` | 查 Mermaid 渲染 | `deno task test-diagrams`，需先 `just _build`，需要 Chromium |
| `cd docs && just _snippets` | 执行正式页面引用的包内教学脚本 | `fr-docs-dev snippets` |
| `cd docs && just _api` | 查 API 参考的 docstring 完整度 | `fr-docs-dev check-api` |
| `cd docs && just _docstrings` | 查全仓 docstring 风格 | `fr-docs-dev check-docstrings` |
| `cd docs && just _report` | 只报告不失败 | 对应子命令加 `--report` |
| 主仓根 `just check-docs`、`just test-docs` | 主仓聚合入口 | `check-docs` 执行站点门禁与 API 漂移；`test-docs` 再执行工具单测、图示和教学脚本 |

表中 `_` 前缀的命令是私有 recipe，不在 `just --list` 里，供单项排障单独调用。

`fr-docs-dev` 的五个子命令是唯一入口，不直接调用包内模块：

| 子命令 | 作用 | 关键参数 |
| --- | --- | --- |
| `fr-docs-dev gen-api` | 生成 `docs/api/` | `--output PATH` 换输出目录，`--no-format` 跳过 prettier |
| `fr-docs-dev check-api` | 检查参考覆盖面的 docstring 缺口 | `--report` 只报告 |
| `fr-docs-dev check-docstrings` | 检查全仓 docstring 风格 | `--report` 只报告 |
| `fr-docs-dev api-drift` | 比较签入的参考与当前源码 | 无 |
| `fr-docs-dev snippets` | 执行正式页面引用的包内教学脚本 | 可选 pattern 过滤；core/std 源码见 `packages/fly_ruler/examples/` |

门禁没有豁免清单：两条 docstring 门禁逐条报告缺失的摘要、`Args:`、`Returns:` 等小节，发现任何一条就以退出码 1 结束，`--report` 只打印不判失败。`check_diagrams.ts` 缺构建产物或缺浏览器时按环境缺失处理，打印原因并以退出码 2 结束，因此不会再出现「跳过校验却看起来通过」。

## 静态阅读服务

`fly_ruler_docs` 的公开入口是 `start`、`serve` 与 `DocsServer`，详细签名见 [API](../../api/docs/)。

- `__init__.py` 声明公开面，导入不读取静态资源或启动服务。
- `cli.py` 处理默认启动、`serve`、`--version` 以及 SIGTERM；SIGINT 和 SIGTERM 都交给服务上下文回收资源。
- `server.py` 通过 `importlib.resources` 定位 `_static/`，持有资源上下文、监听 socket 和后台线程。`start` 在 Uvicorn 完成启动后返回，随后才打开浏览器；端口冲突和启动错误直接交回调用者。
- `DocsServer.close()` 请求关闭并等待线程退出，释放静态资源；可重复调用，不退出宿主 Python 进程。`serve` 在当前线程等待，Ctrl+C 触发关闭后返回。

路由先按真实文件或目录处理；无扩展路径缺失时再查找同名 `.html`。目录入口、显式 HTML、JS/CSS 与查询参数沿用 Starlette 的静态文件行为。未知页面和资源返回 404，不回退到首页；目录越界和指向站点外的链接不允许访问。监听默认仅本机，开放到其他主机时由调用方管理网络访问。

服务依赖 Starlette/Uvicorn，不依赖 core/std 业务模块，也不跨包调用 `std.runtime._web` 私有实现。包内缺少 `index.html` 时启动失败；服务不把根仓 `docs/` 当作隐式资源来源。版本来自安装的 `fly-ruler` 元数据，不单独维护文档运行包版本。

相关行为检查：在 `packages/fly_ruler/` 执行 `just test-python-one tests/docs`；`just check` 包含阅读包的 lint、格式与严格类型检查。

## 构建与分发闭包

`docs/justfile` 的 `build` 从正式正文生成 `.vitepress/dist`，随后调用共用 `prepare_web.py docs` 替换阅读包的 `_static`。站点标题和 HTML 中的 `fly-ruler-version` 元数据来自统一 Python 发行的 `project.version`，维护工具的版本不影响阅读内容版本。

`packages/fly_ruler/justfile` 的 `build` 依次准备 Graph、Plot 和 Docs，再通过现有构建后端调用 Maturin。Maturin 收录 `fly_ruler_docs`、`py.typed` 与全部站点资源。构建后端只验证已有资源，不安装前端依赖、不生成 API、不启动服务器；缺首页或 JavaScript 时明确失败。editable 入口不要求预先准备网页。

sdist 同样携带预构建站点，因此独立解包后重建 wheel 不依赖根 `docs/` 或 Node，但依然需要原有 Rust 编译工具链。运行时直接服务安装后的文件，不解压额外归档，不访问源码工程。

发行工作流的 `web-assets` 作业按主仓固定 gitlink 取得 quad、F16、GTM、proto、stick 文档来源，一次构建站点；统一网页 artifact 以 `packages/fly_ruler/python/` 为共同根交付各平台，另以 `docs-site` artifact 保留独立静态站点。各平台不重新构建前端。`verify_wheel.py`/`verify_sdist.py` 检查分发闭包，独立安装验收还会请求深层页面、搜索资源、字体和图片，并核对文档与发行版本。

体积使用最终归档与安装后文件分别统计；wheel 的 DEFLATE 压缩不等于 HTTP gzip/Brotli。当前本地服务不额外预压缩资源，避免重复副本与解压缓存。

## 扩展点

| 改动目标与源码位置 | 首先验证 |
| --- | --- |
| **新增或修改一页**：`docs/guide/`、`docs/examples/`、`docs/reference/`、`docs/dev/` 与 `docs/.vitepress/navigation/` | `cd docs && just _build && just _links`、`cd docs && just _prose` |
| **改阅读服务或资源准备**：`python/fly_ruler_docs/`、`scripts/prepare_web.py` | 在包目录运行 `just test-python-one tests/docs`，再实际安装候选 wheel |
| **改导航、侧边栏或 Markdown 插件**：`docs/.vitepress/config.mts` | `cd docs && just _build`，公式、代码块语言与命令要过 production build |
| **改主题、`Mermaid` 组件或样式**：`docs/.vitepress/theme/` | `cd docs && just _build && just _diagrams` |
| **修改 core/std 教学脚本或片段**：`packages/fly_ruler/examples/` | `cd packages/fly_ruler && just test-examples`；主线可用 `--backend all --output <目录>`，std workflow 用 `--output <目录>` |
| **改链接、正文或图示门禁**：`docs/scripts/check_links.ts`、`check_prose.ts`、`check_diagrams.ts` | `cd docs && just _links`、`just _prose`、`just _diagrams`；脚本改动先过 `deno task lint` 与 `deno task check` |
| **改 API 参考生成器**：`docs/src/fly_ruler_docs_tools/reference/generate.py` | `cd docs && just api`，再 `cd docs && just _drift` |
| **改 docstring 规则**：`docs/src/fly_ruler_docs_tools/policy/style_rules.py`、`check_docstrings.py`、`reference/check_api_docs.py` | `cd docs && just _api`、`just _docstrings`，必要时加 `--report` |
| **改参考覆盖范围**：`docs/src/fly_ruler_docs_tools/reference/packages.py` 的 `PACKAGES` 与 `public_surface.py` | `cd docs && just api && just _drift`，确认页面增减符合预期 |
| **新增工具子命令**：`docs/src/fly_ruler_docs_tools/cli.py` | `cd docs && uv run fr-docs-dev --help`，再跑 `just check` |
| **新增门禁或入口**：`docs/justfile`、`docs/deno.jsonc`，以及在根 `justfile` 接上 `check-docs` 与 `test-docs` | 主仓根 `just check-docs`、`just test-docs` |

## 验证

| 命令 | 覆盖范围 |
| --- | --- |
| `cd docs && just check` | 构建、格式、Deno lint/类型、ruff、mypy、链接、正文、两条 docstring 门禁 |
| `cd docs && just test` | `check` 加图示、教学脚本执行与参考漂移 |
| `cd docs && just _drift` | 重新生成 `docs/api/` 并与签入版本逐字节比较 |
| `cd docs && just pre-commit` | 完整 `test`（包含 `check`） |
| 主仓根 `just check-docs` | 站点门禁与 API 漂移 |
| 主仓根 `just test-docs` | `check-docs` 加工具单测、图示和教学脚本 |
| `.github/workflows/check-workspace.yml` | 文档改动时在远程跑格式检查与生产构建；完整内容、API 漂移、教学脚本和图示回归在本地完成 |

`just check` 不依赖浏览器，`just test` 才跑图示门禁，远程只执行格式检查与生产构建，因此完整文档验收在本地装有 Chromium 的机器上执行；缺浏览器时 `just _diagrams` 以退出码 2 报环境缺失，不会被误读成通过。链接与图示门禁都读 `docs/.vitepress/dist`，缺产物时报「找不到构建产物 dist/，请先执行 `just _build`」。`check_prose.ts` 扫正式用户、示例、错误、开发者正文与首页，`docs/api/` 的生成内容不参与；`fr-docs-dev check-docstrings`（`docs/src/fly_ruler_docs_tools/policy/check_docstrings.py`）扫全仓 `.py` 与 `.pyi`，跳过虚拟环境、缓存与构建目录。

## 相关页面

- [docs 组件](/start/local-docs)：安装、使用范式与排障
- [core 实现](core.md)：声明、编译与后端的落点
- [API 参考](../../api/index.md)：公开签名
- [开发者手册](../index.md)：分层与验证入口
- [安装与开发环境](/start/installation)：本地环境与文档站依赖
