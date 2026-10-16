# graph：把编译产物读成系统拓扑

`fr-graph` 读取编译产物里的轻量系统描述 `system/system_ir.json`，在浏览器里把模型拓扑画成可交互的节点图。服务端确认清单是受支持 schema 的 `system` 产物，再按清单里的 SHA-256 校验和核对系统 IR 原文，然后把这份描述交给前端；压缩后的可执行计划与外部数值载荷留在磁盘上。

![Graph 工作台：左侧系统概览、中间节点画布、右侧检视面板](/images/graph/graph-dsl-overview.png)

graph 只读编译产物，不参与建模、编译和仿真；要改模型请回到 core 或模型包。

## 用途

| 你想要的能力 | 入口 |
| --- | --- |
| 看一个模型的块、子系统与连接 | `fr-graph serve --artifact <产物目录>`，浏览器打开服务打印的地址 |
| 顺着连接查数据的来路与去路 | 点节点、连接行或边，画布、左栏与右栏同时定位 |
| 进入子系统层级与回退 | 双击子系统节点，或用面包屑、路径跳转回到任意上层与当前层的子系统 |
| 区分真实连接与求导依赖 | 左栏「连接」栏目分成两组，画布上实线是连接、虚线是 Jacobian 依赖 |
| 确认当前打开的是哪份产物 | `GET /api/health` 返回 `artifact` 与 `system` 两个路径 |
| 让脚本读取系统描述 | `GET /api/system` 返回完整 `SystemData` |
| 在源码里调前端 | `just dev-server` 与 `just dev-web` |
| 对照数据格式 | `packages/fly_ruler/graph/test_data/test_system.json` |

产物清单必须声明 `schema_version=6` 和 `layout_version=2`，系统产物的 `kind` 是 `system`。给一个构建目录时，服务按清单 mtime 选择最新的受支持 schema 产物，再沿 `dependencies` 找到系统层产物；系统、计划、后端、native 与工程产物目录都能作为输入，直接指向其中的 `manifest.json` 也可以。

## 安装

`fr-graph` 以独立二进制分发：Release 提供 `fr-graph-<平台>.tar.gz`（Windows 是 `.zip`），包内只有程序与 `LICENSE`，不附带安装脚本。下载后解压并将程序目录加入 PATH，或在 Linux x86_64 安装到用户目录：

```bash
# 私有仓库需先用 gh auth login 登录有仓库权限的账号
gh release download --repo WindLX/FlyRuler --pattern 'fr-graph-linux-x86_64.tar.gz'
tar -xzf fr-graph-linux-x86_64.tar.gz
install -Dm755 fr-graph/fr-graph ~/.local/bin/fr-graph
```

可在 `gh release download` 后加 `vX.Y.Z` 下载指定版本。Windows 下载 `fr-graph-windows-x86_64.zip`，解压后运行 `fr-graph.exe`；其他平台以目标 Release 的实际附件为准。

源码树保留 `packages/fly_ruler/graph/scripts/install.sh`，支持下列选项。其 Release 下载模式使用匿名 GitHub 地址，仅适用于公开仓库；私有资产使用上面的授权下载方式，或用 `--source` 安装本地构建：

| 选项               | 作用                                            |
| ------------------ | ----------------------------------------------- |
| `--version vX.Y.Z` | 取指定版本的 Release 资产；默认 `latest`        |
| `--source DIR`     | 从本地源码树安装，不下载 Release 资产           |
| `--no-build`       | 配合 `--source`：只用已构建的二进制，缺失即报错 |
| `--prefix DIR`     | 装到 `DIR/bin`；默认 `~/.local`                 |
| `--dir BIN_DIR`    | 直接指定可执行文件目录                          |
| `--uninstall`      | 只删除该目录里的 `fr-graph`，缓存与用户数据保留 |
| `--dry-run`        | 只打印下载地址与目标路径，不下载、不构建        |
| `--help`           | 打印用法                                        |

改工具源码时可以用 `--source` 直接从本地仓库安装：`DIR` 可以是仓库根、包目录或工具目录，脚本体认含 `justfile` 与 `version.json` 的那一层，优先使用已构建的 `bin/fr-graph`，没有就用 `just build` 现场构建（要求 PATH 里有 `just`）。`--source` 与 `--version` 互斥，`--no-build` 只与 `--source` 一起用，`--dry-run` 只打印计划、不构建也不写入；源码安装的目标版本号取自工具目录的 `version.json`。

```bash
# 从仓库根安装（自动定位到 packages/fly_ruler/graph）
sh packages/fly_ruler/graph/scripts/install.sh --source /path/to/FlyRuler

# 只用已经构建好的二进制，不在安装时构建
sh packages/fly_ruler/graph/scripts/install.sh --source /path/to/FlyRuler --no-build
```

改工具源码时才需要从源码构建：

```bash
cd packages/fly_ruler/graph
just setup            # pnpm install
just build            # 先构建前端 dist/，再编译出 bin/fr-graph
```

从源码构建后直接运行 `packages/fly_ruler/graph/bin/fr-graph`（Windows 下 `just build` 写出 `bin/fr-graph.exe`）。运行期只需要 `--allow-read` 与 `--allow-net`。

## 使用范式

从编译产物到浏览器窗口的完整流程：

```bash
# 1. 编译模型，产物目录由编译程序打印；也可用 results/ 下已有的产物
uv run --extra jax python packages/fly_ruler/examples/mainline/hybrid_system.py \
  --backend all --output results/hybrid_recording

# 2. 启动 Graph
fr-graph serve --artifact results/hybrid_recording/numpy/artifacts --port 8001
```

服务启动后打印实际监听的地址与选中的产物目录，浏览器打开该地址即可看到节点图。

`serve` 是默认子命令，`fr-graph` 后面不写子命令时按 `serve` 执行。`--artifact` 没有默认值，缺省时取进程工作目录下的 `build/flyruler`，并在其中选择最新的受支持 schema 产物（schema 6 / layout 2）：

```bash
# 在仓库根目录执行
fr-graph serve                                       # 等价于 --artifact build/flyruler
fr-graph serve --artifact build/flyruler             # 显式指定搜索根目录
fr-graph serve --artifact build/flyruler/Root        # 指向某个产物所在的层级

# 用仓库里的样例产物直接启动
fr-graph serve --artifact packages/fly_ruler/graph/test_data/artifact/system/manifest.json
```

`--host` 默认 `127.0.0.1`，`--port` 默认 `18001`，两者只影响监听本身。`system_ir.path` 按清单所在目录解析，允许指向产物目录之外；`packages/fly_ruler/graph/test_data/artifact/system/manifest.json` 的路径就写成 `../../test_system.json`。

## 界面总览

窗口分四块：顶栏给出系统名与全局开关，左栏是系统概览面板，中间是节点画布，右栏是检视面板。

| 区域 | 内容 |
| --- | --- |
| 顶栏 | 系统名与产物描述、面包屑与路径跳转、刷新、概览、检查器、主题、界面语言 |
| 概览面板 | 当前层级的统计卡、五个栏目与折叠控制；点其中的条目等于在画布上选中对应元素 |
| 画布 | 节点、连接、小地图与视图工具条；双击子系统进入下一层 |
| 检视面板 | 按选中项显示块、子系统、暴露端口、连接或 Jacobian 的详情 |

左右两栏可以用顶栏的「概览」与「检查器」按钮收起，拖动栏边的把手调整宽度；开合状态、宽度、主题与界面语言都跨会话保留。

## 系统概览面板

面板顶部是当前层的统计卡：模块、连接、端口三个数量。下面五个栏目各自独立折叠，栏目头右侧的计数与列表长度一致。

| 栏目 | 内容 |
| --- | --- |
| 暴露输入 | 当前层对外暴露的输入端口，标 `IN` |
| 暴露输出 | 当前层对外暴露的输出端口，标 `OUT` |
| 子系统 | 可进入的下一层，行尾的箭头表示还能继续下钻 |
| 模块 | 当前层的块，行尾给出 `type_id`；合成块标出 `Jacobian`、`Effect` 或 `Expr` |
| 连接 | 「输入到输出」与「Jacobian 依赖」两组，每行前缀 `I/O` 或 `JAC`，正文是 `源引用 → 目标引用` |

![系统概览面板：统计卡、五个栏目，以及连接的「输入到输出」与「Jacobian 依赖」两组](/images/graph/graph-panel-overview.png)

栏目头右侧的「全展开」与「全收起」一次切换全部栏目，每个栏目的折叠状态分别记住。

![五个栏目全部收起，只留栏目名与计数](/images/graph/graph-panel-collapsed.png)

点连接行等于在画布上选中该连接：对应的边、两端的节点与右栏的详情同时联动。

## 画布

画布用 Vue Flow 渲染、dagre 排列顺序，节点右侧的端口列与对端对齐以减少连线交叉。

| 节点 | 画法 | 说明 |
| --- | --- | --- |
| 块 | 带端口行的卡片 | 标题区是名字与 `type_id`，每个端口一行，给出名称、`[维度]`、dtype、单位与流形徽章 |
| 合成块 | 迷你节点 | `Jacobian`、`Effect`、`Expr` 默认收成一行；勾选画布右上角的「展开表达式节点」后展开成完整卡片 |
| 子系统 | 带导出端口的卡片 | 标题区给出内部模块数与子系统数，并列出该层导出的输入输出；双击进入该层 |
| 暴露输入、暴露输出 | `IN` / `OUT` 胶囊 | 当前层对外暴露的端口，分列在语义区域的左右两侧 |

悬停临时高亮，单击持久选中，点击空白清除。选中后自身用主色描边，与它相连的节点和边用次级色，其余元素保持原样；实线是真实连接，虚线是 Jacobian 依赖。

![选中 inner 子系统：自身、相关节点与相连的边同时高亮](/images/graph/graph-highlight-canvas.png)

画布左下角是视图工具条：放大、缩小、适配画布、锁定节点位置。锁定后节点不再随拖动移动，便于对照连线；再次点击解锁。选中的元素移出可视区时视图会自动平移过去，已经在视野内则保持当前缩放。右下角的小地图给出全局位置，网格背景给出缩放参照。

## 连接与 Jacobian 依赖

连接沿用 core 的完整路径语义，正文里的 `源引用 → 目标引用` 与 IR 里的 `src`、`dst` 一一对应。选中连接后右栏显示两端的端口卡片与连接属性：

![连接选中：左栏行、画布边与两端节点同时联动](/images/graph/graph-connection-canvas.png)

![连接检视：源与目标端口卡片，以及连接 ID、端口与暴露标记](/images/graph/graph-connection-inspector.png)

端口卡片给出名称、引用、dtype、维度、单位与流形，端点属于子系统导出端口时同样解析出来。

Jacobian 块在画布上是带 `JAC` 标签的迷你节点，它有 `output` 与 `wrt` 两个虚拟输入，分别用虚线连到求导目标与求导坐标的真实来源。左栏「Jacobian 依赖」组里的 `JAC` 行、画布上的虚线与右栏的求导元数据是同一份信息：

![Jacobian 块的求导元数据：求导目标、求导坐标、维度、流形与结果路径](/images/graph/graph-jacobian-inspector.png)

选中求导块时，检视面板逐项列出 `block_path`、`name`、`output_path`、`wrt_path`、两者的维度与流形、`result_path` 与 `scope_path`，名称与维度直接来自 IR 里的 `jacobian` 字段。

## 层级导航

双击子系统节点进入该层，画布换成该层的块与连接；左栏出现「返回上级」按钮。顶栏的面包屑把当前路径逐级列出，点任意一级即可回到那一层，房子图标回到根层。

![面包屑：房子图标回到根层，之后的每一段对应一层子系统](/images/graph/graph-breadcrumb.png)

![进入 inner 子系统：该层的块、导出端口与「返回上级」](/images/graph/graph-subsystem-canvas.png)

面包屑右侧的输入框按子系统名跳转：候选覆盖当前层可进入的下一层子系统，匹配顺序是名称或完整路径前缀、叶子名前缀、首字母缩写、任意位置子串；↑ 与 ↓ 在候选间移动，Enter 跳转，Esc 关闭。输入不匹配任何子系统时输入框转为错误色，此时 Enter 不生效。

![按 `n` 匹配到子系统 inner，并给出完整路径](/images/graph/graph-breadcrumb-suggest.png)

跳转与下钻都会在布局完成后选中目标并把它居中。

## 检视面板

右栏的内容随选中项变化；没有选中项时给出提示。块的详情分三段：标题区给出名字、语义标签与 `输入 / 输出 / 状态 / 离散状态 / 参数` 计数，路径段给出在 IR 里的完整路径，下面是配置项。

![块检视：语义标签、端口卡片与单位、流形、说明](/images/graph/graph-quad-inspector.png)

| 选中项 | 详情 |
| --- | --- |
| 块 | 语义标签与五类计数、完整路径、输入与输出端口卡片、状态、离散状态、参数、配置项、动力学与表达式 |
| 子系统 | 层级路径、内部模块与子系统计数、导出的输入输出端口 |
| 暴露端口 | 端口名、路径、dtype、维度、单位与描述 |
| 连接 | 源与目标端口卡片，以及连接 ID、两端端口名、是否暴露输入输出 |
| Jacobian | 求导块的标题区、配置项，以及作为输入的 `output`、`wrt` 虚拟端口引用 |

## 真实模型示例

四旋翼模型可以直接编译出 graph 能读的产物：

```bash
cd models/fr_quad
uv run python examples/inspect_model.py     # 等价于 just example-inspect
```

命令打印产物目录与尺寸统计（`x`、`xdot`、`u`、`p`、`y` 的维数），随后启动服务：

```bash
fr-graph serve --artifact models/fr_quad/build/flyruler --port 18001
```

该模型有 13 个模块、59 条连接与 21 个暴露输出，画布自动适配到可见范围后仍能看出信号从输入到输出的走向：

![四旋翼模型：13 个模块、59 条连接、21 个暴露输出](/images/graph/graph-quad-overview.png)

解析式的模型（含 Jacobian）可以用 core 的示例编译：

```bash
uv run python packages/fly_ruler/examples/core/dsl.py --output build/flyruler-demo
fr-graph serve --artifact build/flyruler-demo --port 18001
```

这个示例声明了 `fr.jacobian(output=inner.response, wrt=command, name="effectiveness")`，因此在左栏能看到「Jacobian 依赖」组与 `JAC` 迷你节点。

## 主题与语言

顶栏的太阳按钮在浅色与深色之间切换，缺省跟随系统的 `prefers-color-scheme`。语言下拉在中文与 English 之间切换，界面文案、节点标签与检视面板字段名同时更新。

面板宽度、栏目折叠状态、主题与语言写在浏览器的 localStorage 里：`fr-graph-theme`、`fr-graph-locale`、`fr-graph-left-panel-width`、`fr-graph-right-panel-width`、`fr-graph-collapsed-sections`。清掉这些键即可回到缺省视图。

## HTTP 接口

| 路由          | 方法 | 响应                                               |
| ------------- | ---- | -------------------------------------------------- |
| `/api/health` | GET  | `{"status": "ok", "artifact": "…", "system": "…"}` |
| `/api/system` | GET  | 完整系统描述，即前端渲染拓扑所用的 `SystemData`    |
| 其余路径      | GET  | 前端静态资源，未命中时回退 `dist/index.html`       |

`artifact` 是选中清单所在目录，`system` 是系统产物根目录，用它们可以确认服务到底选了哪份产物。

## 示例

- `packages/fly_ruler/graph/test_data/artifact/` 与 `packages/fly_ruler/graph/test_data/test_system.json`：可直接启动的样例产物
- `packages/fly_ruler/graph/README.md`：命令、产物约定与数据格式
- [首个完整任务](../quickstart.md)：编译一次记录并与 Graph、Plot 对照

## 块与系统描述

独立 Graph 读取 `system_ir.json` 中的 `description`：选中 Block 或子系统后，右侧检视面板在名称与路径之后显示完整说明；左侧系统概览显示当前系统说明，下钻时切换为子系统的说明。Block、System 和 Port 描述统一使用 Markdown 渲染，支持标题、粗体、列表、引用、链接、表格、行内代码和代码块，并保留普通文本的换行。空描述或未提供该字段的旧产物不显示说明区块；端口卡片需要默认说明时仍使用现有文案。

说明来自 Python 声明函数的 docstring，写法见[块与系统的描述](../concepts/modeling.md#块与系统的描述)。修改说明后需要重新生成编译产物，再由 Graph 打开新的产物。

### 数学公式与长说明

公式由 KaTeX 渲染：行内使用 `$...$` 或 `\(...\)`，独立公式使用 `$$...$$` 或 `\[...\]`，也可以使用语言标记为 `math` 的代码块。Python 中含 TeX 反斜杠的说明推荐使用原始字符串：

```python
@fr.block
def Motor() -> None:
    r"""电机动力学。

    - 输入：归一化控制量 $u \in [0, 1]$。
    - 输出：**推力**，单位为 `N`。

    $$
    \tau \dot{T} + T = k u
    $$
    """
    u = fr.input("u", (1,), description=r"控制量 $u \in [0, 1]$。")
```

所有描述默认显示最多 144px 高度，长说明可用“展开说明／收起说明”按钮切换；短说明完整显示且不显示按钮，切换对象后恢复折叠。长段落和长标识符自动换行；代码块、宽表格及过长公式在各自的区域横向滚动，不撑宽侧栏。原生 HTML 标记按文字显示，链接按 MarkdownIt 的协议规则校验；KaTeX 禁用外部资源和 HTML 命令。无效公式以可读原文及错误提示显示，其他说明仍正常渲染。代码中的 `$` 不触发公式解析，需要展示普通美元符号时可写 `\$`。

### 输入输出的自然布局

系统输入和输出保留在节点图的左侧与右侧，纵向位置靠近所连端口的高度；一个端口连接多个节点时取这些高度的中位数。上下间距可以不同，只有相邻节点重叠时才进行让位，按测量尺寸保留最小间隔。高节点和低节点的对应系统端口因而可以保持自然位置，减少强行居中排列造成的斜线与交错。

## 排障

| 现象 | 先查什么 |
| --- | --- |
| 提示 `No FlyRuler artifact with a supported schema found under:` | `--artifact` 是否指向编译产物或其上层构建目录；模型是否用当前 `fly-ruler` 编译 |
| 提示 `Artifact checksum mismatch:` | 产物里的 `system_ir.json` 是否被手工改动，或换行、编码被改写 |
| 提示 `Unsupported FlyRuler artifact schema` | 清单是否声明 `schema_version=6` 和 `layout_version=2`；旧产物须从模型声明重新编译 |
| 提示 `Artifact has no system dependency:` | 该产物的 `dependencies` 是否指向系统产物 |
| 页面能开但没有图 | `GET /api/system` 是否返回系统描述；产物是否为受支持 schema 的系统产物 |
| 端口被占用 | 换一个 `--port`，或确认没有另一个 `fr-graph` 在监听 |
| 左栏「连接」栏目没有 `JAC` 行 | 该层的块是否带 `jacobian` 字段；Jacobian 依赖只在存在求导块时出现 |
| 路径跳转没有候选 | 当前层是否还有子系统；候选只列出可进入的下一层子系统 |
| 用 `deno run` 直接启动时报缺少权限 | 加上 `--allow-read` 与 `--allow-net`，或改用 `deno task dev`；编译后的单文件可执行程序把这两项权限写进了程序本身 |

## 相关页面

- [graph 实现](../../dev/components/graph.md)：Deno 服务、公开接口与扩展点
- [core 组件](core.md)：产物的编译与后端
- [开发者手册](../../dev/index.md)：分层与验证入口
