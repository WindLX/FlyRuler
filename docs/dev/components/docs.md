# docs 实现：站点结构、生成器与门禁

`docs/` 既是独立的 VitePress 工程，也是文档门禁的所在地：Deno 与 TypeScript 脚本读构建产物检查链接、正文与图示，Python 脚本解析源码生成 API 参考、检查 docstring 并执行示例。这页说明页面怎么组织、`docs/justfile` 暴露哪些入口，以及改一处要动哪些文件、跑哪些验证。使用方式见 [docs 组件](../../guide/components/docs.md)。

## 架构原理

```mermaid
flowchart LR
    sources["docs/guide/、docs/dev/<br/>docs/api/、docs/examples/"] --> site["VitePress + config.mts<br/>KaTeX 与 Mermaid"]
    site --> dist["docs/.vitepress/dist"]
    sources --> pydoc["gen_api_reference.py<br/>check_api_docs.py、check_docstrings.py"]
    dist --> tsgate["check_links.ts、check_prose.ts<br/>check_diagrams.ts"]
    pydoc --> entry["cd docs && just test"]
    tsgate --> entry
```

内容分四块：`docs/guide/` 是用户手册，`docs/dev/` 是开发者手册，`docs/api/` 是由生成器写入的公共 API 参考，`docs/examples/` 是教学脚本。页面不复制教学代码，而是用 `<<< @/examples/hybrid_recording.py#plant` 这类写法引入 `docs/examples/` 里的 region，片段源与文档共用同一份代码。

`docs/.vitepress/config.mts` 是站点的唯一登记处：它设定标题、语言、导航与侧边栏，接上 KaTeX 公式与把 `mermaid` 围栏替换成 `Mermaid` 组件的 Markdown 插件，并用 `srcExclude` 排除 `docs/AGENTS.md`。`docs/api/` 的侧边栏由 `apiSidebar()` 与 `apiSidebarItems()` 按目录自动生成，其余页面必须在配置里逐条登记，路由与 Markdown 文件路径一致。构建产物是 `docs/.vitepress/dist`。

主题在 `docs/.vitepress/theme/`：`index.ts` 继承默认主题并全局注册 `Mermaid` 组件；`components/Mermaid.vue` 解出 base64 后的图源码，调用 `mermaid.render` 写入容器，渲染失败时输出 `<pre class="flyruler-mermaid-source">` 作为回退块；`style.css` 覆盖图内节点行高，让 Mermaid 的度量与 VitePress 的正文行高对齐，避免标签最后一行被节点边框裁掉。

门禁分两层。Deno 与 TypeScript 一层读 `docs/.vitepress/dist`：`docs/scripts/check_links.ts` 校验链接、锚点、片段源、资源与页面登记，`docs/scripts/check_prose.ts` 校验中文正文，`docs/scripts/check_diagrams.ts` 用 Chromium 量 Mermaid 标签是否被裁剪。Python 一层读源码与 `docs/examples/`：`docs/scripts/gen_api_reference.py` 生成 `docs/api/`，`docs/scripts/check_api_docs.py` 与 `docs/scripts/check_docstrings.py` 校验 docstring，`docs/scripts/run_snippets.py` 执行示例，公共规则在 `docs/scripts/_docstring_rules.py`。`docs/justfile` 把两层串成入口，`docs/deno.jsonc` 定义 Deno 任务。

API 参考覆盖八个 Python 包：`fly_ruler_core`、`fly_ruler_std`、`fr_quad`、`fr_gtm`、`fr_f16`、`fr_evtol`、`fly_ruler_proto_python` 与 `fly_stick`，各自的源码搜索根写在 `docs/scripts/gen_api_reference.py` 的 `PACKAGES` 里。graph、plot 与 docs 三个部分是 Deno 与 TypeScript 程序，没有 Python 导入名，因此不生成 API 页。

## 公开接口

| 命令 | 作用 | 覆盖范围 |
| --- | --- | --- |
| `cd docs && just setup` | 安装文档站前端依赖 | `CI=true pnpm install --frozen-lockfile` |
| `cd docs && just fmt` | 格式化 Markdown 与脚本 | `prettier --write --prose-wrap never .vitepress *.md guide dev api examples scripts` |
| `cd docs && just dev` | 起本地开发服务器 | `pnpm docs:dev` |
| `cd docs && just build` | 生成生产构建 | `pnpm docs:build`，产物在 `docs/.vitepress/dist` |
| `cd docs && just preview` | 预览构建结果 | `pnpm docs:preview` |
| `cd docs && just api` | 从源码 docstring 生成 API 参考 | `gen_api_reference.py`，再用 Prettier 格式化 `docs/api/` |
| `cd docs && just api-drift` | 校验生成页与源码同步 | 比对 `git status --porcelain -- api` 的前后快照，覆盖整个 `docs/api/` |
| `cd docs && just check` | 构建加快速门禁 | `build`、`test-api`、`test-docstrings` |
| `cd docs && just test` | 构建加全部门禁 | `build`、`test-links`、`test-prose`、`test-diagrams`、`test-snippets`、`test-api`、`test-docstrings` |
| `cd docs && just pre-commit` | 交付前入口 | `check`、`test`、`api-drift` |
| `cd docs && just test-links` | 查链接、锚点、片段源与页面登记 | `scripts/check_links.ts`，需先 `just build` |
| `cd docs && just test-prose` | 查中文正文 | `scripts/check_prose.ts` |
| `cd docs && just test-diagrams` | 查 Mermaid 渲染 | `scripts/check_diagrams.ts`，需先 `just build`，需要 Chromium |
| `cd docs && just test-snippets` | 逐个执行教学脚本 | `scripts/run_snippets.py` |
| `cd docs && just test-api` | 查 API 参考的 docstring 完整度 | `scripts/check_api_docs.py` |
| `cd docs && just test-docstrings` | 查全仓 docstring 风格 | `scripts/check_docstrings.py` |
| `cd docs && just report-api`、`report-docstrings` | 只报告不失败 | 对应脚本加 `--report` |
| 主仓根 `just check-docs`、`just test-docs` | 主仓聚合入口 | 分别转调 `cd docs && just check` 与 `cd docs && just test` |

两条 docstring 门禁都带基线，默认只报基线之外的新增项。`docs/scripts/api_docs_baseline.txt` 登记 114 个 API docstring 缺口，每行写作「包 + 模块路径 + 对象名」，只有包与模块路径的行覆盖该模块全部对象；`docs/scripts/docstring_style_baseline.txt` 登记 2 处风格缺口，都在脚本模块的 docstring 里，分别来自 `packages/fly_ruler/plot/scripts/generate_test_data.py` 与 `packages/fly_ruler_proto/scripts/update_version.py`。用 `--update-baseline` 把当前快照写回基线。

## 扩展点

| 改动目标与源码位置 | 首先验证 |
| --- | --- |
| **新增或修改一页**：`docs/guide/`、`docs/dev/` 与 `docs/.vitepress/config.mts` | `cd docs && just build && deno task test-links`、`cd docs && just test-prose` |
| **改导航、侧边栏或 Markdown 插件**：`docs/.vitepress/config.mts` | `cd docs && just build`，公式、代码块语言与命令要过 production build |
| **改主题、`Mermaid` 组件或样式**：`docs/.vitepress/theme/` | `cd docs && just build && deno task test-diagrams` |
| **新增教学脚本或片段**：`docs/examples/` | `cd docs && just test-snippets`，脚本必须接受 `--output <目录>` |
| **改链接、正文或图示门禁**：`docs/scripts/check_links.ts`、`check_prose.ts`、`check_diagrams.ts` | `cd docs && deno task test-links`、`just test-prose`、`just test-diagrams` |
| **改 API 参考生成器**：`docs/scripts/gen_api_reference.py` | `cd docs && just api`，再 `cd docs && just api-drift` |
| **改 docstring 规则或基线**：`docs/scripts/check_api_docs.py`、`check_docstrings.py`、`_docstring_rules.py` 与两个基线文件 | `cd docs && just test-api`、`cd docs && just test-docstrings`，必要时加 `just report-api` 或 `just report-docstrings` |
| **新增门禁或入口**：`docs/justfile`、`docs/deno.jsonc`，以及在根 `justfile` 接上 `check-docs` 与 `test-docs` | 主仓根 `just check-docs`、`just test-docs` |

改 API 参考的覆盖范围时先动 `PACKAGES`，再跑 `just api` 与 `just api-drift`；新增页面时先登记 `docs/.vitepress/config.mts`，再跑链接门禁确认没有孤儿页。

## 验证

| 命令 | 覆盖范围 |
| --- | --- |
| `cd docs && just check` | 构建、API 参考门禁与 docstring 风格门禁 |
| `cd docs && just test` | 构建、链接、正文、图示、示例、API 与 docstring 风格 |
| `cd docs && just api-drift` | 重跑生成器并比对整个 `docs/api/` 的工作区状态 |
| `cd docs && just pre-commit` | `check`、`test` 与 `api-drift` 串联 |
| 主仓根 `just check-docs` | 转调 `cd docs && just check` |
| 主仓根 `just test-docs` | 转调 `cd docs && just test` |
| 主仓根 `just test-docs-sample` | 直接执行 `docs/scripts/run_snippets.py`，不构建站点 |

链接与图示门禁都读 `docs/.vitepress/dist`，缺产物时报「找不到构建产物 dist/，请先执行 `just build`」。`check_prose.ts` 只扫 `docs/guide/`、`docs/dev/` 与首页，`docs/api/` 的生成内容不参与；`check_docstrings.py` 扫全仓 `.py` 与 `.pyi`，跳过虚拟环境、缓存与构建目录。`check_diagrams.ts` 找不到 Chromium 时只打印 `[warn]` 并跳过，退出码仍为 0，因此它在本机可能给出空结果。

## 相关页面

- [docs 组件](../../guide/components/docs.md)：安装、使用范式与排障
- [core 实现](core.md)：声明、编译与后端的落点
- [API 参考](../../api/index.md)：公开签名
- [开发者手册](../index.md)：分层与验证入口
- [安装与开发环境](../../guide/installation.md)：本地环境与文档站依赖
