# docs：文档站与门禁

`docs/` 是这个文档站的源码：用户手册在 `docs/guide/`，开发者手册在 `docs/dev/`，公共 API 参考由 `docs/scripts/gen_api_reference.py` 从源码 docstring 生成并写入 `docs/api/`，教学脚本放在 `docs/examples/`，检查脚本放在 `docs/scripts/`。站点用 VitePress 构建，数学公式走 KaTeX，图示走 Mermaid，一套 `just` 入口覆盖写作、构建、预览与门禁。读完这页你能在本地起站点、写一页并把它接进门禁，再按报错定位到具体脚本。

## 用途

| 你想要的能力 | 入口 |
| --- | --- |
| 起草一页并实时预览 | `cd docs && just dev` |
| 生成生产构建 | `cd docs && just build` |
| 预览构建结果 | `cd docs && just preview` |
| 提交前一次跑完检查 | `cd docs && just pre-commit` |
| 只做构建与快速检查 | `cd docs && just check` |
| 跑完整文档测试 | `cd docs && just test` |
| 重新生成 API 参考 | `cd docs && just api` |
| 校验生成页与源码同步 | `cd docs && just api-drift` |
| 格式化 Markdown 与脚本 | `cd docs && just fmt` |
| 只看门禁报告 | `cd docs && just report-api`、`cd docs && just report-docstrings` |
| 在主仓根跑文档门禁 | `just check-docs`、`just test-docs` |

`just check` 是 `build`、`test-api` 与 `test-docstrings` 的串联；`just test` 在它之外还跑链接、正文、图示与示例；`just pre-commit` 再把 `api-drift` 接上。完整清单见 `cd docs && just --list`。

## 安装

文档站是独立的 pnpm 工程，有自己的 `docs/pnpm-lock.yaml`，需要 Node、pnpm 与 Deno（版本要求见[安装与开发环境](../installation.md)）；Python 门禁脚本用仓库根的 `.venv/bin/python` 执行。先装 Python 侧依赖，再在 `docs/` 里装前端依赖：

```bash
# 仓库根：建立 .venv 与 Python 依赖
just setup

# 文档站自己的根目录：安装前端依赖
cd docs
just setup     # CI=true pnpm install --frozen-lockfile
```

`docs/package.json` 固定 VitePress `2.0.0-alpha.20`，并声明 Mermaid、KaTeX、`markdown-it-texmath`、Prettier 与 Vue 的版本；Deno 任务定义在 `docs/deno.jsonc`。

## 使用范式

写作、构建、预览与门禁按下面的顺序走。

### 写一页

用户手册放 `docs/guide/`，开发者手册放 `docs/dev/`。每个组件与模型各两页，一页写用途、安装、使用范式、示例与排障，一页写架构原理、公开接口、扩展点与验证，两页互链。

新增页面必须在 `docs/.vitepress/config.mts` 登记路由与侧边栏，路由与 Markdown 文件路径保持一致；未登记的页面会被 `deno task test-links` 报出来。

教学片段放 `docs/examples/`，页面用 `<<< @/examples/std_workflow.py#block` 这样的写法引入；`docs/examples/` 是片段唯一来源，每个脚本都要接受 `--output <目录>` 参数。`docs/api/` 下的内容由 `just api` 生成，不要手工编辑，参考内容的改动从源码 docstring 或生成脚本入手。

### 构建与预览

```bash
cd docs
just build     # 生成 docs/.vitepress/dist
just preview   # 预览构建结果；改动后需要重新 build
```

> [!NOTE]
>
> `just build` 的产物是 `docs/.vitepress/dist`。链接与图示门禁都读这个目录，缺产物时报「找不到构建产物 dist/，请先执行 `just build`」。

### 跑门禁

```bash
cd docs
just check       # 构建 + API 参考门禁 + docstring 风格门禁
just test        # 构建 + 链接 + 正文 + 图示 + 示例 + API + docstring 风格
just pre-commit  # check、test 与 api-drift 串联
```

| 命令（在 `docs/` 下） | 覆盖范围 |
| --- | --- |
| `just test-links` | 相对与根路径链接、`.md`、`.html` 与目录写法、锚点、`<<<` 片段源文件、图片与 `public/` 资源、页面登记与 `archive/` 链接 |
| `just test-prose` | `docs/guide/`、`docs/dev/` 与首页的中文正文：禁用词、堆叠否定与 RST 残留 |
| `just test-diagrams` | 含 Mermaid 的页面：标签是否被节点边框裁掉、渲染失败是否回退成源码块 |
| `just test-snippets` | 逐个执行 `docs/examples/*.py`，每个脚本都要接受 `--output <目录>` |
| `just test-api` | API 参考会渲染的公开对象：摘要、`Args:`、`Returns:`、`Raises:` 与 `Examples:` 代码块 |
| `just test-docstrings` | 全仓 `.py` 与 `.pyi` 的 docstring 风格：RST 残留与未知 Google section |

主仓根的 `just check-docs` 与 `just test-docs` 分别转调这里的 `just check` 与 `just test`，根 `just pre-commit` 会带上它们。

## 示例

- `docs/examples/hybrid_recording.py`：同一份声明编译到 NumPy、CasADi 与 CPU JAX，十步递推与手推结果逐点比对，写入 Parquet 后按完整路径读回；`--output` 默认 `results/hybrid_recording`
- `docs/examples/std_workflow.py`：用标准块搭一个被控对象，在声明期取大气参数，用 `SimulationContext` 与 `SyncLoop` 推进，记录后读回；`--output` 默认 `results/std_workflow`

在仓库根直接跑一个示例：

```bash
uv run --extra jax python docs/examples/hybrid_recording.py --output results/hybrid_recording
```

门禁里由 `just test-snippets` 在临时目录逐个执行；只想跑匹配的脚本时用 `.venv/bin/python docs/scripts/run_snippets.py <子串>`。页面上用 `<<< @/examples/hybrid_recording.py#plant` 这类写法取 region，[首个完整任务](../quickstart.md)与 [std 组件](std.md)都引用同一份源码。

## 排障

| 现象 | 先查什么 |
| --- | --- |
| 链接或锚点报错 | 目标文件与标题层级；锚点按构建产物 HTML 里的 `id` 校验 |
| 页面没出现在侧边栏 | 是否在 `docs/.vitepress/config.mts` 登记，路由是否与 Markdown 路径一致 |
| 报「找不到构建产物 dist/」 | 先执行 `cd docs && just build`；链接与图示门禁都读 `docs/.vitepress/dist` |
| Mermaid 图回退成代码块 | 图语法与渲染错误；`cd docs && just test-diagrams` 会报出失败页面与「Mermaid 渲染失败，页面回退了源码块」 |
| 图示门禁直接跳过 | 找不到 Chromium 时它只打印 `[warn]` 并跳过，退出码仍为 0；用 `FLYRULER_CHROMIUM` 指向浏览器可执行文件 |
| 正文门禁报禁用词 | 去掉进度与自我指涉的表述，并把堆叠否定改成直述 |
| 预览里看不到新页面 | 生产预览只认识构建时的文件，重新执行 `cd docs && just build` |

## 相关页面

- [docs 实现](../../dev/components/docs.md)：站点结构、生成器与门禁
- [开发者手册](../../dev/index.md)：分层与验证入口
- [安装与开发环境](../installation.md)：本地环境与文档站依赖
- [首个完整任务](../quickstart.md)：页面引用的端到端示例
