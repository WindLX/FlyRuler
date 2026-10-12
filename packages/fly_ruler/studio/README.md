# FlyRuler Studio

`fly_ruler_studio` 是实验性的统一工作台，保留在本目录用于源码开发；正式文档、CI 与独立 Graph/Plot 入口继续使用现有实现。Studio 的 Deno 进程提供浏览器界面与本地 HTTP 接口，把落盘的 Parquet 记录读成曲线，把编译产物读成模型拓扑，并运行外部 TypeScript 脚本生成视图。它组合 Graph 与 Plot 的功能，主命令为 `fr-studio`；本目录构建的 `fr-plot` 与 `fr-graph` 是同一实验程序的别名。

支持编译为单文件 CLI：普通查看、浏览模型与导出 Python 不需要 Node/Deno；运行外部 TS 脚本需要 PATH 中有 Deno，运行导出的 Python 需要 PyArrow/Matplotlib。

## 源码运行

```bash
just setup
just dev-server --open results
# 另一终端启动前端开发服务
just dev-web

# 构建本机实验程序；产物在本目录 bin/
just build
./bin/fr-studio --version
```

本地实验直接运行构建产物。目录中保留安装器代码，其版本参数写法为 `--version v0.1.2`；正式发布入口由根 CI 管理。Studio 独立于 Python wheel，根目录的 Graph/Plot 命令不转发到它。

## 使用

```bash
# 裸启动：空白工作区，或恢复上一次会话；不扫描当前目录
fr-studio

# 显式登记一个数据目录、一个编译产物根或一个脚本；都只是登记资源，不改变启动语义
fr-studio serve --data-dir results --artifact build/flyruler --script analysis/comparison.ts

# 也可用 --open 直接添加任意文件或目录
fr-studio serve --open results --open models/fr_quad/build/flyruler

# 离线生成与当前二进制同源的类型、示例和 deno task 配置
fr-studio script init analysis

# 运行 (`serve`) 是默认子命令，不带子命令时等价于 `fr-studio serve`
fr-plot serve --data-dir results     # 历史别名，同一软件
fr-graph serve --artifact build/flyruler
```

浏览器打开服务打印的地址后，左侧是资源库与文档标签，中央是绘图页或模型页。界面不会扫描进程工作目录：所有数据目录、产物目录和脚本都来自 `--data-dir`、`--artifact`、`--script`、`--open` 参数，或用户在资源库里手动添加的根。

### 资源库

资源库按「用户显式添加的根」组织。每个根是文件或目录，拥有跨会话稳定的 `id`；根下的资源用相对路径与 `rootId` 标识，选择资源后按相对路径或绝对路径读取。发现只发生在所选根内部：不向上寻找 `artifacts` 目录，不跟随符号链接扫描，也不把记录目录的同级产物当作隐式来源。数据源来自 Parquet 文件与同目录的 `<stem>_metadata.json`，模型来源来自编译产物清单，脚本来源来自 TS 文件。

### 绘图页

绘图页把变量拖入面板构建曲线。面板预设为 `1×1`、`1×2`、`2×1`、`2×2`、`2×3`、`3×3`，布局用 GridStack 排布、Dockview 组织停靠视图，图表用 ECharts 渲染。目录监听递归处理根内的 Parquet 与 metadata 变化并刷新缓存；新增数据不触发脚本，脚本文件变化只提示修改，由用户手动重跑。

### 模型页

模型页读取编译产物里的轻量系统描述 `system/system_ir.json`，把模型拓扑画成可交互节点图（Vue Flow + dagre）。从一条曲线点击端口可以单向追溯到编译产物中的具体端口：记录侧只写 `artifact_key`、后端名与执行顺序，Studio 在已登记的资源根里按 `artifact_key` 定位清单并校验 IR，再按列名匹配端口。关联只给唯一精确匹配：按 `artifact_key` 唯一命中清单、清单校验和与 IR 一致且列名唯一对应端口时才标为已关联；无法唯一确定时按未关联处理，并给出原因（缺 `artifact_key`、没有匹配的清单、匹配歧义、校验和不一致或列名无法唯一对应端口）。

### 脚本

外部 TS 脚本默认导出一个接收 `PlotContext`（`roots` 与 `sources`）的函数，返回完整 `PlotView`。每个脚本拥有自己独立的绘图文档（plotdoc），绘图文档与脚本结果互不悄悄覆盖：重跑脚本前，如果脚本有未保存修改或当前绘图页有 GUI 改动，会先确认再覆盖。脚本支持相邻本地辅助模块；子进程只读脚本入口解析到的本地模块、已登记的资源根与数据源路径、临时目录，只写结果文件。缺失引用默认跳过并报告警告，`missing: 'strict'` 时拒绝整个候选视图。

`fr-studio script init <目录>` 离线写出与当前二进制同源的类型、示例和 Deno 检查配置，已有同名文件不覆盖。运行脚本需要外部 Deno；缺少 Deno 时查看记录、浏览模型与导出 Python 仍然可用，脚本状态会带明确的错误说明。

### 工作区

工作区可自动保存到平台缓存目录，也可显式 `save-file`/`load-file` 到用户选择的位置。工作区文件里的每个资源条目自带 `id`、`rootId`、`relativePath`、`kind` 与 `name`；加载时按这些稳定标识恢复引用，搬移目录后可在界面里把对应根重定位到新位置（relocate，`PATCH /api/resources/:rootId`），根 id 保持不变，资源再按 `rootId` 与 `relativePath` 重新解析。历史 Plot 快照需要在界面中显式导入，不会自动迁移。Matplotlib Python 导出只导出当前所选绘图页，可携带实际引用的原始 Parquet。

## CLI 命令

| 命令 | 说明 |
| --- | --- |
| `fr-studio` / `fr-studio serve` | 启动服务（默认命令）；不带参数时为空白工作区或恢复上次会话 |
| `fr-studio --data-dir DIR` | 登记一个数据目录；只是资源，不改变启动语义 |
| `fr-studio --artifact DIR` | 登记一个编译产物根 |
| `fr-studio --script FILE` | 登记一个脚本文件，不自动运行 |
| `fr-studio --open PATH` | 登记任意文件或目录，可重复 |
| `fr-studio script init DIR` | 离线生成类型、示例与检查配置，不覆盖已有文件 |
| `fr-studio --version` / `--help` | 版本号来自 `version.json` |

`serve` 参数：`--host`（默认 `127.0.0.1`）、`--port`（默认 `18000`）、`--dev`（静态资源禁用缓存，错误附带堆栈）。

## 缓存

程序运行时在平台缓存目录存储工作区状态：Linux `~/.cache/fr-studio/`，macOS `~/Library/Caches/fr-studio/`，Windows `%LOCALAPPDATA%/fr-studio/Cache/`。工作区也可显式保存到文件；换机器或清理缓存后重新登记资源根，或从保存的工作区文件加载。

## 数据与产物要求

每个 `.parquet` 视为一个数据集，推荐列结构 `batch`、`step`、`time` 与 `category:name`/`category:name[index]`；无 `:` 的列以及 `batch`、`step`、`time` 不进入变量树。同目录的 `<stem>_metadata.json` 存在即随数据集返回。模型页读取受支持 schema（2/3/4/5）的 `system` 产物或自包含 bundle，也可直接指向 `manifest.json`。

## 开发

技术栈：运行时 Deno、前端构建 Node.js；后端 Hono + DuckDB Node API + Cliffy；前端 Vue 3 + Pinia + ECharts + Vue Flow + Monaco，停靠视图用 Dockview 8.4.1、面板栅格用 GridStack 14.0.0；构建 Vite + Tailwind CSS；打包 `deno compile` 单文件可执行程序。

```bash
just setup          # 安装前端依赖
just check          # 格式、lint、Vue 类型与 Deno 类型
just test           # 前端单测、服务端回归与隔离的 Python 导出
just build          # 构建 bin/fr-studio，并写出 fr-plot、fr-graph 别名
just test-binary    # 验证已构建二进制
```

```text
packages/fly_ruler/studio/
├── server/        # Deno 服务端：CLI、Hono 应用、记录查询、模型读取、脚本与导出
├── src/           # Vue 前端：绘图页、模型页与共享工作区
├── examples/      # 随二进制分发的脚本示例
├── scripts/       # 安装脚本与测试数据生成
├── tests/         # 服务端、前端与二进制回归
├── bin/           # CLI 编译产物
├── deno.jsonc     # Deno 配置
└── package.json   # Node 前端依赖
```

`packages/fly_ruler/graph` 与 `packages/fly_ruler/plot` 保留独立的前端、服务端、可执行入口和安装器；它们的 justfile 继续验证与构建各自实现。Studio 通过本目录的 justfile 单独开发和验证。
