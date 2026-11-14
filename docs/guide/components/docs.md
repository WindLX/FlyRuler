# docs：本地阅读与站点维护

`fr-docs` 在浏览器中打开包内的静态文档，`fr-docs-dev` 负责源码仓库中的 API 生成和检查。安装 `fly-ruler` 后即可运行 `fr-docs`；只阅读文档不需要 Node、pnpm 或 Deno；维护站点时才使用根 `docs/` 工程及其工具链。

## 阅读内置文档

```bash
fr-docs
# 不自动打开浏览器，使用终端打印的地址
fr-docs serve --no-open
# 指定端口；已被占用时直接报错
fr-docs serve --port 18002
fr-docs --version
```

默认只监听 `127.0.0.1`，由系统分配可用端口，服务就绪后打开浏览器。终端显示实际地址；Ctrl+C 关闭服务。`--host` 可以更改监听主机，对外监听时需自行限制访问范围。

在 Python 程序中使用后台服务：

```python
import fly_ruler_docs as docs

with docs.start(open_browser=False) as server:
    print(server.url)
    # 在上下文内使用文档服务，退出时释放监听与后台线程
```

`docs.serve()` 阻塞运行，Ctrl+C 关闭后返回调用者；`docs.start()` 就绪后返回句柄，`server.close()` 可重复调用。服务只读取包内 `_static/`，不执行示例、不创建 Python 环境，也不从源码目录自动构建站点。缺少内置资源时会明确报错。站点标题显示文档所属的 FlyRuler 版本；版本随包更新，不在启动时下载最新文档。公开契约见 [文档阅读 API](../../api/docs/)。

## 维护站点

`docs/` 是这个文档站的源码：用户手册在 `docs/guide/`，任务示例索引在 `docs/examples/`，错误参照在 `docs/errors/`，开发者手册在 `docs/dev/`，公共 API 参考由 `uv run fr-docs-dev gen-api` 从源码 docstring 生成并写入 `docs/api/`，core/std 教学脚本保存在 `packages/fly_ruler/examples/` 并由页面直接引用，门禁脚本放在 `docs/scripts/`（Deno）与 `docs/src/fly_ruler_docs_tools/`（Python）。站点用 VitePress 构建，数学公式走 KaTeX，图示走 Mermaid，一套 `just` 入口覆盖写作、构建、预览与门禁。读完这页你能在本地起站点、写一页并把它接进门禁，再按报错定位到具体环节。

## 用途

| 你想要的能力             | 入口                                |
| ------------------------ | ----------------------------------- |
| 起草一页并实时预览       | `cd docs && just dev`               |
| 准备独立站点与阅读包网页 | `cd docs && just build`             |
| 生成生产构建             | `cd docs && just _build`            |
| 预览构建结果             | `cd docs && just preview`           |
| 提交前一次跑完检查       | `cd docs && just pre-commit`        |
| 只做构建与快速检查       | `cd docs && just check`             |
| 跑完整文档测试           | `cd docs && just test`              |
| 重新生成 API 参考        | `cd docs && just api`               |
| 校验生成页与源码同步     | `cd docs && just _drift`            |
| 格式化 Markdown 与脚本   | `cd docs && just fmt`               |
| 只看门禁报告             | `cd docs && just _report`           |
| 在主仓根跑文档门禁       | `just check-docs`、`just test-docs` |

`_` 前缀的 recipe（如 `just _build`、`just _links`）是私有的，不在 `just --list` 里，供单项排障单独调用。

`just check` 是无需浏览器的门禁：构建、格式、Deno lint 与类型、ruff、mypy、链接、正文与两条 docstring 门禁；`just test` 在它之外还跑图示与示例，并校验生成结果没有漂移；`just pre-commit` 执行包含 `check` 的完整 `test`。完整清单见 `cd docs && just --list`。

## 安装

文档站是独立的 uv + deno + pnpm 项目：Python 工具用 `uv` 管理（`docs/pyproject.toml` 与 `docs/uv.lock`），站点依赖用 `pnpm` 管理（`docs/pnpm-lock.yaml`），Deno 只跑门禁脚本并缓存 `@std` 依赖。需要 Node、pnpm、Deno 与 uv（版本要求见[安装与开发环境](../installation.md)），装依赖都在 `docs/` 下完成：

```bash
cd docs
just setup     # CI=true pnpm install --frozen-lockfile && uv sync
```

`docs/package.json` 固定 VitePress `2.0.0-alpha.20`，并声明 Mermaid、KaTeX、`markdown-it-texmath`、Prettier 与 Vue 的版本；`docs/pyproject.toml` 声明 `fr-docs-dev` 命令与 griffe 依赖；Deno 任务定义在 `docs/deno.jsonc`。

## 使用范式

写作、构建、预览与门禁按下面的顺序走。

### 写一页

用户手册放 `docs/guide/`，开发者手册放 `docs/dev/`。组件与模型按用户手册和开发者手册分开组织；概览页链接具体章节，两侧按组件职责互链。任务示例索引放在 `docs/examples/`，错误标识与可运行修复说明放在 `docs/errors/`。

新增页面必须在 `docs/.vitepress/config.mts` 登记路由与侧边栏，路由与 Markdown 文件路径保持一致；未登记的页面会被 `deno task test-links` 报出来。

core/std 教学片段直接从包内示例引入，例如 `<<< @/../packages/fly_ruler/examples/std/workflow.py#block`；core 主线与 std workflow 都接受 `--output <目录>`，主线还可用 `--backend all` 对比三个后端。`docs/api/` 下的内容由 `just api` 生成，不要手工编辑，参考内容的改动从源码 docstring 或生成脚本入手。

### 构建与预览

```bash
cd docs
just preview   # 自动先构建，再预览 docs/.vitepress/dist
just dev       # 改页面时用这个，带热更新
```

> [!NOTE]
>
> `just _build` 的产物是 `docs/.vitepress/dist`。链接与图示门禁都读这个目录，缺产物时报「找不到构建产物 dist/，请先执行 `just _build`」。

### 跑门禁

```bash
cd docs
just check       # 无浏览器门禁：构建、格式、lint、类型、链接、正文与 docstring
just test        # 完整门禁：check 加图示、示例与参考漂移
just pre-commit  # 完整 test，包含 check
```

| 命令（在 `docs/` 下） | 覆盖范围 |
| --- | --- |
| `just _links` | 相对与根路径链接、`.md`、`.html` 与目录写法、锚点、`<<<` 片段源文件、图片与 `public/` 资源、页面登记与 `archive/` 链接 |
| `just _prose` | `docs/guide/`、`docs/examples/`、`docs/errors/`、`docs/dev/` 与首页的中文正文：禁用词、堆叠否定与 RST 残留 |
| `just _diagrams` | 含 Mermaid 的页面：标签是否被节点边框裁掉、渲染失败是否回退成源码块 |
| `cd ../packages/fly_ruler && just test-examples` | 运行 core/std 包内已交付的离线示例 |
| `just _api` | API 参考会渲染的公开对象：摘要、`Args:`、`Returns:`、`Raises:` 与 `Examples:` 代码块 |
| `just _docstrings` | 全仓 `.py` 与 `.pyi` 的 docstring 风格：RST 残留与未知 Google section |

主仓根的 `just check-docs` 执行站点检查和 API 漂移，`just test-docs` 在此之上执行工具单测、图示与教学源；根 `just pre-commit` 会带上这些检查。

## 示例

- [快速上手](../quickstart.md)：复制完整 NumPy 一阶模型，修改增益并比较曲线，不要求源码开发环境。
- [任务示例索引](../../examples/index.md)与[错误参照](../../errors/index.md)：按学习目标或实际错误选择脚本。

- `packages/fly_ruler/examples/mainline/hybrid_system.py`：同一份混合连续/离散系统编译到 NumPy、CasADi 与 CPU JAX，十步递推与手推结果逐点比对，写入 Parquet 后按完整路径读回；显式 `--output` 可保留结果到 `results/hybrid_recording`
- `packages/fly_ruler/examples/std/workflow.py`：用标准块搭一个被控对象，在声明期取大气参数，用 `SimulationContext` 与 `SyncLoop` 推进，记录后读回；`--output` 默认 `results/std_workflow`

在仓库根直接跑一个示例：

```bash
uv run --extra jax python packages/fly_ruler/examples/mainline/hybrid_system.py --backend all --output results/hybrid_recording
```

core/std 的已交付示例由 `cd packages/fly_ruler && just test-examples` 运行；页面上用 `<<< @/../packages/fly_ruler/examples/mainline/hybrid_system.py#plant` 这类写法取 region，[混合系统实作](../tutorials/hybrid-system.md)与 [std 组件](std.md)都引用包内同一份源码。

## 排障

| 现象 | 先查什么 |
| --- | --- |
| `Docs static site is missing from the package` | 阅读包缺少内置站点资源；使用包含完整站点的发行包，源码维护者应准备包内 `_static/`，服务不会自动构建 |
| 链接或锚点报错 | 目标文件与标题层级；锚点按构建产物 HTML 里的 `id` 校验 |
| 页面没出现在侧边栏 | 是否在 `docs/.vitepress/config.mts` 登记，路由是否与 Markdown 路径一致 |
| 报「找不到构建产物 dist/」 | 先执行 `cd docs && just _build`；链接与图示门禁都读 `docs/.vitepress/dist` |
| Mermaid 图回退成代码块 | 图语法与渲染错误；`cd docs && just _diagrams` 会报出失败页面与「Mermaid 渲染失败，页面回退了源码块」 |
| 图示门禁报环境缺失 | 找不到 Chromium 或构建产物时它打印原因并以退出码 2 结束；用 `FLYRULER_CHROMIUM` 指向浏览器可执行文件，或先跑 `just check` |
| 正文门禁报禁用词 | 去掉进度与自我指涉的表述，并把堆叠否定改成直述 |
| 预览里看不到新页面 | 生产预览只认识构建时的文件，重新执行 `cd docs && just _build` |
| 预览页面能打开但没有样式 | 重新构建会换掉 `dist/assets/` 里的哈希文件名，而长期运行的预览进程仍在用旧 HTML，于是引用到已删除的 CSS；结束旧进程后重启 `just preview` |

## 相关页面

- [docs 实现](../../dev/components/docs.md)：站点结构、生成器与门禁
- [开发者手册](../../dev/index.md)：分层与验证入口
- [安装与开发环境](../installation.md)：本地环境与文档站依赖
- [混合系统实作](../tutorials/hybrid-system.md)：页面引用的端到端示例
