# FlyRuler 文档站（`docs/`）

这份 README 面向**维护这个站点的人**。它不发布到站点，也不参与门禁扫描（`check_links.ts` 的 `skippedPages` 与 `.vitepress/config.mts` 的 `srcExclude` 都排除了它）；站点的硬性约束另见 [`AGENTS.md`](AGENTS.md)。

## 这是什么

`docs/` 同时是三样东西：

1. **站点**：VitePress 构建的首课（`start/`）、深度指南与模型集成手册（共用 `guide/` 路径）、任务案例（`examples/`）、参考（`reference/`）、开发者手册（`dev/`）与 API 参考（`api/`），数学公式走 KaTeX，图走 Mermaid。
2. **生成器**：`fr-docs-dev gen-api` 从公开 Python 包的源码 docstring 生成 `api/**`。
3. **门禁集合**：链接与锚点、中文正文、Mermaid 渲染、示例脚本、API 参考覆盖面和全仓 docstring 风格。

三件事都由 `just` 收口：日常命令见下表，单项排障入口是 `_` 前缀的私有 recipe。

## 目录结构

| 路径 | 作用 | 能否手工编辑 |
| --- | --- | --- |
| `start/` | 安装、首课与离线阅读 | 能 |
| `guide/` | 深度指南按仿真任务组织；顶栏「模型与集成」使用 `handbooks.md` 总览和 `components/` 下的独立手册。ROS 2 教程正文在本站，其命令和示例以 ROS 2 子仓为准 | 能 |
| `examples/` | 按任务、难度和依赖索引真实教学源，参与格式、链接、正文和片段检查 | 能 |
| `reference/` | 术语表、Python 错误码、Rust 模型检查诊断与无编号排障入口，复现引用同一教学源 | 能 |
| `dev/` | 开发者手册正文 | 能 |
| `api/` | API 参考（`fr-docs-dev gen-api` 生成） | **不能**，只有 `api/index.md` 是人工导航 |
| `../packages/fly_ruler/examples/` | core/std 教学脚本与页面片段来源 | 能 |
| `scripts/` | Deno 文档门禁 | 能 |
| `src/fly_ruler_docs_tools/` | Python 工具包，入口 `fr-docs-dev` | 能 |
| `.vitepress/` | 站点配置、主题与导航目录（`navigation/`） | 能 |
| `justfile` | 命令入口 | 能 |
| `pyproject.toml`、`uv.lock` | Python 工具的独立 uv 项目与锁文件 | 能 |
| `package.json`、`pnpm-lock.yaml` | 站点与 npm 依赖 | 能 |
| `deno.jsonc`、`deno.lock` | Deno 门禁的配置与锁文件 | 能，但见「常见问题」 |
| `../models/fr_quad/docs/`、`../models/fr_f16/docs/`、`../models/fr_gtm/docs/`、`../packages/fly_stick/docs/`、`../packages/fly_ruler_proto/docs/` | 子模块的文档事实源，经 `<!--@include-->` 转发到本站壳页 | 能 |

`check_links.ts` 与 `check_prose.ts` 除了扫 `docs/`，还会扫 `../models/fr_quad/docs/`、`../models/fr_f16/docs/`、`../models/fr_gtm/docs/`、`../packages/fly_stick/docs/` 与 `../packages/fly_ruler_proto/docs/` 下的 `guide/`、`dev/`（分别挂到 `guide/components/<组件或模型>/` 与 `dev/components/<组件或模型>/`），并要求每个事实源文件在根站存在同名壳页；缺目录时只提示、不报错，方便在子模块单独检出时使用。

子模块正文用相对路径引用同级 `assets/*.png`，图片事实源在 `../packages/fly_ruler_proto/docs/guide/assets/`。`pnpm docs:build` 先运行 `scripts/prepare_assets.mjs`，把这些图片复制到 `guide/components/proto/assets/` 与 `dev/components/proto/assets/`，复制目录已进 `.gitignore`；`just _build`、`just check` 与 `just test` 共用此构建入口。`just _assets` 可单独同步截图。

壳页与事实源的目录层级一一对应（`guide/components/proto/` ↔ `packages/fly_ruler_proto/docs/guide/`，`dev/components/proto/advanced/` ↔ `packages/fly_ruler_proto/docs/dev/advanced/`），所以 `config.mts` 关掉了 include 的 URL 重写（`markdown.include.rebaseRelativeUrls: false`）。这样正文里的 `../01-architecture.md`、`advanced/udp-session.md`、`assets/*.png` 都按壳页位置解析，既不会被指到 `docs/` 之外判成死链，也不会让截图变成站外资源；新增壳页时保持同一套层级即可，不要依赖 VitePress 的自动重写。

`fr-docs-dev` 有五个子命令：`gen-api`（生成参考）、`check-api`（公开面 docstring 覆盖）、`check-docstrings`（全仓 docstring 风格）、`api-drift`（比对签入的生成结果）、`snippets`（执行正式页面引用的包内教学脚本）。

## 快速开始

```bash
cd docs
just setup    # CI=true pnpm install --frozen-lockfile && uv sync
just dev      # 热更新服务器，改 Markdown 立即生效
```

## 命令

日常命令（完整列表见 `just --list`）：

| 命令 | 作用 | 什么时候用 |
| --- | --- | --- |
| `just setup` | 装 pnpm 站点依赖与 uv 工具依赖 | 克隆仓库后、锁文件变化后 |
| `just fmt` | prettier、`deno fmt`、`ruff format` 落盘 | 提交前统一格式 |
| `just api` | 重新生成 `docs/api/**`（会写文件） | 改了源码 docstring 之后 |
| `just dev` | VitePress 热更新开发服务器 | 写页面时 |
| `just build` | 构建独立站点并暂存到 Python 阅读包 | 准备 wheel/sdist 网页资源 |
| `just preview` | 先构建再预览 `dist/` | 交付前看生产构建效果 |
| `just check` | 无浏览器门禁（CI 用的就是它） | 改完页面先跑一次 |
| `just test` | 完整门禁：`check` + 图示 + 示例 + API 漂移 | 交付前 |
| `just pre-commit` | `test` 的别名 | 提交前 |

单项入口是私有 recipe，不出现在 `just --list` 里，但可以直接调用：

| 命令 | 对应门禁 |
| --- | --- |
| `just _build` | 生产构建，产物在 `.vitepress/dist` |
| `just _links` | 链接、锚点、`<<<` 片段来源与导航登记 |
| `just _prose` | `guide/`、`dev/` 与首页的中文正文用词 |
| `just _diagrams` | Mermaid 标签是否被节点边框裁切（需 Chromium） |
| `just _snippets` | 执行正式页面引用的 `../packages/fly_ruler/examples/` 教学脚本 |
| `just _api` | 公开面 docstring 完整度 |
| `just _docstrings` | 全仓 `.py`、`.pyi` 的 docstring 风格 |
| `just _report` | 只报告 API 与 docstring 缺口，不算失败 |
| `just _drift` | 签入的 `api/` 与当前源码生成结果逐字节比对 |

## 门禁与退出码

- **`just check`（无浏览器）**：构建、prettier/`deno fmt`/ruff 格式检查、`deno lint` 与 `deno check`、`ruff check`、`mypy`、链接、正文、API 覆盖与全仓 docstring。轻量 CI 执行文档格式检查与站点构建；生成器回归、API 漂移、正式引用的教学脚本由本地 `just test-docs` 执行。
- **`just test`**：`check` 再加图示裁切、示例脚本执行与 API 漂移比对。图示门禁需要 Chromium，所以不进 CI。
- **退出码**：`0` 通过；`1` 有缺口或问题；`2` 环境缺失（找不到 Chromium、缺少构建产物、解释器不可用），不会被误读成通过。
- 链接与图示门禁都读 `docs/.vitepress/dist`，所以它们要求先构建（`check`、`preview` 都会自动构建）。
- 图示门禁用 `FLYRULER_CHROMIUM` 指定浏览器可执行文件；找不到浏览器时以退出码 2 报「环境缺失」。

## 静态站点与 Python 分发

`just build` 生成 `.vitepress/dist/` 并通过共用的 `packages/fly_ruler/scripts/prepare_web.py docs` 完整替换 `packages/fly_ruler/python/fly_ruler_docs/_static/`。前者可以部署到静态站点服务，后者随统一 `fly-ruler` wheel/sdist 分发；两者来自同一次构建，生成目录均不签入 Git。

站点标题和 HTML 版本元数据从 `packages/fly_ruler/pyproject.toml` 的 `project.version` 读取，`smol-toml` 只在前端构建时解析该文件，不使用维护工具的独立版本。API 生成仍由 `just api` 显式执行；构建站点不会改写签入的 API 页。

在包目录执行 `just build-docs` 只准备文档资源；`just build` 准备 Graph、Plot、Docs 后构建 wheel。发行构建缺任一站点的首页或 JavaScript 时失败，editable 安装不要求提前构建站点。从 sdist 重建 wheel 使用其内置静态文件，不需要根文档工程或 Node；原有 Rust 编译条件仍需满足。

wheel 自带 ZIP 压缩，安装后静态文件展开；不在 wheel 内再嵌套站点压缩包，也不在启动时创建解压缓存。发布时记录最终文件大小并检查 PyPI 的单文件与项目总额度。

## 写一页的流程

1. 先选读者任务：首次运行放 `start/`，学原理和用法放 `guide/`，复现结果放 `examples/`，查词和查错放 `reference/`；实现和贡献流程放 `dev/`。
2. 在 `.vitepress/navigation/` 对应的目录登记一次。链接门禁检查产物中的真实侧栏和翻页。
3. 需要引用源码时用 `<<< @/../packages/fly_ruler/examples/xxx.py#region` 引入片段；`../packages/fly_ruler/examples/` 是 core/std 教学片段唯一来源，**片段导入不要包在代码围栏里**，VitePress 不会展开围栏内的 `<<<`（链接门禁会直接报错）。
4. 子模块（`fr_quad`、`fr_f16`、`fr_gtm`、`fly_stick`、`fly_ruler_proto`）的章节正文写在该子模块的 `docs/` 里，根站只放一行 include 的壳页（`<!--@include: ../../../../packages/fly_ruler_proto/docs/guide/01-install.md-->`），正文与壳页同名同序；站点路由与侧边栏都指向壳页。写成一段一行，不要手工折行。
5. 新术语先写进 `reference/index.md`，再在正文使用。
6. 跑 `just check`；交付前跑 `just test`。

Markdown 格式化由 prettier 负责，`package.json` 的 `format`/`format:check` 已把五个子模块的 `docs/` 一起纳入 glob；手工排版请在段落里保持单行，让 prettier 决定折行。

## API 参考的修改流程

1. 改 Python docstring（包括 std Plot）（Python 生成器的公开面判据在 `src/fly_ruler_docs_tools/reference/`，覆盖面在 `packages.py` 的 `PACKAGES`）。
2. `just api` 重新生成 Python 参考，看一遍 diff；Plot 属于 std，可使用 `uv run fr-docs-dev gen-api --packages fly_ruler_std`。
3. `just check` 会跑 `check-api` 与 `check-docstrings`；`just test` 的 `_drift` 会拦住「改了源码却忘了重新生成」。

`api/` 下的页面由生成器写，手工改动会在下一次生成或漂移比对时被发现（唯一例外是 `api/index.md`，它是人工导航页）。

## 常见问题

| 现象 | 原因与处理 |
| --- | --- |
| 页面能打开但没有样式 | 长时间运行的 `vitepress preview` 进程仍在用旧 HTML，而重建换了 `dist/assets/` 的哈希文件名，引用的 CSS 已不存在。结束旧进程后重启 `just preview`（或直接用 `just dev`） |
| 预览里看不到新页面 | 生产预览只认识构建时的文件，重新执行 `just preview` |
| 报「找不到构建产物 dist/」 | 先执行 `just _build` 或直接跑 `just check` |
| 构建报 `Include file not found` | 子模块没检出：`fr_quad`、`fr_f16`、`fr_gtm`、`fly_stick`、`fly_ruler_proto` 的 `docs/` 是章节正文的事实源，缺文件时 VitePress 直接失败。执行 `git submodule update --init --recursive`；`just check` 与预览都依赖它 |
| 图示门禁以退出码 2 结束 | 机器上没有 Chromium，或没有带图页面；用 `FLYRULER_CHROMIUM` 指向浏览器，或改用不含图示门禁的 `just check` |
| `deno.lock` 里出现 npm 包 URL | `deno.jsonc` 的 `nodeModulesDir` 必须是 `manual`：站点依赖由 pnpm 装，Deno 只跑门禁脚本；改成 `auto` 会把 npm 包写进锁并绑定当前镜像，换环境就报 registry origin 不匹配 |
| 想知道还差多少 docstring 缺口 | `just _report`（只报告，不失败） |

## 与 `AGENTS.md` 的分工

README 讲**怎么用**：目录、命令、流程、排障。`AGENTS.md` 只写**硬约束**：文档与实现的一致性要求、导航登记、禁止手改 `api/`、正式正文不写完成状态、AI 协作规则等。
