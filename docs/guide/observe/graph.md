# graph：在浏览器查看编译模型拓扑

编译模型后，调用 `graph.serve(model)` 就能在浏览器查看块、子系统、端口和连接；不必先保存模型，也支持无磁盘缓存的编译结果。已有磁盘产物则交给 Python 接口或 `fr-graph` CLI 打开。Graph 是 std 的运行时工具，读取启动时的拓扑快照，不执行模型。

![Graph 工作台：左侧系统概览、中间节点画布、右侧检视面板](/images/graph/graph-dsl-overview.png)

模型对象直接提供内存拓扑；磁盘输入按清单定位拓扑文件并校验大小和摘要。两条路径都不加载执行计划、后端源码、DLL 或独立数值载荷；要改模型请回到 core 或模型包。

## 用途

| 你想要的能力 | 入口 |
| --- | --- |
| 在 Python 中查看已编译模型 | `graph.serve(model)`；后台查看用 `graph.start(model)` |
| 看一个磁盘产物的块、子系统与连接 | `fr-graph serve --artifact <产物目录>`，默认自动打开浏览器 |
| 顺着连接查数据的来路与去路 | 点节点、连接行或边，画布、左栏与右栏同时定位 |
| 进入子系统层级与回退 | 双击子系统节点，或用面包屑、路径跳转回到任意上层与当前层的子系统 |
| 区分真实连接与求导依赖 | 左栏「连接」栏目分成两组，画布上实线是连接、虚线是 Jacobian 依赖 |
| 确认当前打开的是哪份产物 | 查看启动日志中的实际选择路径 |
| 让脚本读取系统描述 | `GET /api/system` 返回完整 `SystemData` |
| 在源码里调前端 | `just dev-server` 与 `just dev-web` |
| 对照数据格式 | `packages/fly_ruler/graph/test_data/artifact/system/test_system.json` |

要查看指定模型，传入保存的模型程序、目标程序、源码工程目录或它的 `manifest.json`。要查看最近一次构建，传入上层目录；Graph 按清单修改时间从新到旧选择 core 能打开的第一份索引。执行文件即使缺失，只要拓扑完好就能显示。

## 安装

Graph 是 `fly_ruler_std.runtime.graph` 的运行时工具，网页和 `fr-graph` 命令随 `fly-ruler` 的 Python wheel 安装，不需要 Node 或 Deno：

```bash
uv pip install fly-ruler
uv run fr-graph serve --artifact build/flyruler
# 不加入项目依赖，使用 uv 的隔离工具环境：
uvx --from fly-ruler fr-graph serve --artifact /path/to/artifact
```

远程运行时，给 `fr-graph` 加 `--no-open-browser --print-url` 即可在终端看到实际访问地址；Python 中使用 `graph.start(source, open_browser=False, print_url=True)`。默认不打印启动地址。

Python 版本与 core/std 一致，为 3.12+。Graph 不再独立分发二进制或提供安装脚本。

## 使用范式

### 在 Python 中直接查看模型

```python
from fly_ruler_std.runtime import graph

graph.serve(model)
```

`model` 是已经编译的模型。Graph 从 `model.program.system_ir` 取得快照，不重新编译、不保存临时产物；`store=None` 也可以直接查看。调用默认阻塞并打开浏览器，Ctrl+C 关闭服务并返回调用者，不退出 Python 进程。

需要继续仿真或在 Notebook 中使用时，显式后台启动：

```python
server = graph.start(model, open_browser=False)
print(server.url)
# 继续仿真；查看结束后释放监听端口和后台线程。
server.close()
```

也可以使用 `with graph.start(model, open_browser=False) as server:`，在上下文结束时自动关闭。后台服务属于当前 Python 进程，关闭浏览器标签不会关闭服务。完整教学源覆盖内存模型、保存后查看和已有产物：

```bash
uv run python packages/fly_ruler/examples/std/graph.py
uv run python packages/fly_ruler/examples/std/graph.py --save results/graph-model
uv run python packages/fly_ruler/examples/std/graph.py --artifact results/graph-model
```

`--save` 写入新目录，已有目录不覆盖；再次查看使用 `--artifact`，不重新编译。给示例加 `--serve` 则打开浏览器并阻塞查看。

### 打开磁盘产物

Python 的 `serve`、`start` 也接受路径。CLI 默认搜索当前目录的 `build/flyruler`：

```bash
uv run fr-graph
uv run fr-graph serve --artifact build/flyruler/Root
uv run fr-graph serve --artifact packages/fly_ruler/graph/test_data/artifact/system/manifest.json
uv run fr-graph serve --artifact /path/to/saved-model --no-open-browser
```

支持模型程序、目标程序与源码工程目录，或明确的 `manifest.json`；不接受脱离清单的裸 JSON。构建搜索目录按清单 mtime 选择最新受支持产物，启用 INFO 日志可查看实际选择的路径；选中后校验失败会明确报错，不另选旧产物。

`--host` 默认 `127.0.0.1`，`--port` 默认 `18001`。Python `start` 默认 `port=0`，由系统分配空闲端口，便于同时查看多个模型；`serve` 默认 18001。固定端口冲突会报错，不自动切换。仅在需要其他机器访问时显式指定 `--host 0.0.0.0`；该服务不提供账号或认证。

拓扑由 `artifacts.open(path).topology()` 按清单的文件角色与相对依赖定位，Graph 不拼接内部缓存路径。服务只读取拓扑所需清单和文件，不检查或加载独立数值资产、执行计划、后端源码及 DLL。启动后快照固定，文件变化需要重启服务才能看到。

### 源码开发

```bash
cd packages/fly_ruler/graph
just setup
just build          # 构建网页并复制到 Python 包资源目录
just dev-server serve --artifact test_data/artifact --no-open-browser
# 另一个终端执行 just dev-web，提供前端热更新。
```

只有源码开发与网页构建需要 Node/pnpm。发布的 wheel 与 sdist 自带网页；从发布的 sdist 重建 wheel 不需要 Node/pnpm，但仍需 core 的 Rust/C++ 构建环境。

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

| 路由          | 方法 | 响应                                            |
| ------------- | ---- | ----------------------------------------------- |
| `/api/health` | GET  | `{"status": "ok"}`                              |
| `/api/system` | GET  | 完整系统描述，即前端渲染拓扑所用的 `SystemData` |
| `/`           | GET  | 包内网页首页                                    |
| 静态资源路径  | GET  | 包内 JS/CSS、字体和图片；缺失时返回 404         |
| 未知 `/api/*` | GET  | 404，`{"detail": "Not found"}`                  |

磁盘来源的实际选择路径写在启动日志中。`/api/health` 只表示服务就绪，不返回来源路径。

## 示例

- `packages/fly_ruler/graph/test_data/artifact/` 与 `packages/fly_ruler/graph/test_data/artifact/system/test_system.json`：可直接启动的样例产物
- `packages/fly_ruler/graph/README.md`：命令、产物约定与数据格式
- [混合系统实作](/examples/hybrid-system)：编译一次记录并与 Graph、Plot 对照

## 在右侧查看诊断量

右侧检视面板按组列出诊断的公开路径，并标记「已保留」或「已裁切」。未选中节点时查看当前系统范围；选中子系统、普通块或 Effect 节点时，分别查看该子树、该块或这一条诊断。保留项有单位、类型和说明时会一并显示。

裁掉的诊断只出现在目录中，不会新增画布节点，也没有可采集的值。旧产物没有完整目录时，只显示拓扑中可见的诊断，组标为「分组未知」。保留策略由[模型构建选项](/guide/delivery/compile-options#关闭诊断出口)决定。

## 块与系统描述

Graph 读取拓扑快照中的 `description`：选中 Block 或子系统后，右侧检视面板在名称与路径之后显示完整说明；左侧系统概览显示当前系统说明，下钻时切换为子系统的说明。Block、System 和 Port 描述统一使用 Markdown 渲染，支持标题、粗体、列表、引用、链接、表格、行内代码和代码块，并保留普通文本的换行。空描述或未提供该字段的旧产物不显示说明区块；端口卡片需要默认说明时仍使用现有文案。

说明来自 Python 声明函数的 docstring，写法见[块与系统的描述](/guide/concepts/modeling#块与系统的描述)。修改说明后需要重新编译模型，再重新启动 Graph；使用磁盘来源时同时更新保存的产物。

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

状态与参数卡片显示默认值的实际数值，而不是产物存储对象。标量和短向量直接显示；超过 12 个元素的数组先显示前三个元素，点击预览左侧的三角可展开完整数值。外置数组仅显示类型、形状及资源摘要，Graph 不为预览下载独立数值载荷。

### 输入输出的自然布局

系统输入和输出保留在节点图的左侧与右侧，纵向位置靠近所连端口的高度；一个端口连接多个节点时取这些高度的中位数。上下间距可以不同，只有相邻节点重叠时才进行让位，按测量尺寸保留最小间隔。高节点和低节点的对应系统端口因而可以保持自然位置，减少强行居中排列造成的斜线与交错。

## 排障

| 现象 | 先查什么 |
| --- | --- |
| 提示 `No supported FlyRuler artifact under` | `--artifact` 是否指向编译产物或其上层构建目录；模型是否用当前 `fly-ruler` 编译 |
| 提示 `Artifact checksum mismatch:` | 产物里的 `system_ir.json` 是否被手工改动，或换行、编码被改写 |
| 提示 `Unsupported FlyRuler artifact schema` | 清单是否声明 `schema_version=8` 和 `layout_version=2`；旧产物须从模型声明重新编译 |
| 提示 `Expected one system topology` | 该产物的 `dependencies` 是否指向系统产物 |
| 页面能开但没有图 | `GET /api/system` 是否返回系统描述；产物是否为受支持 schema 的系统产物 |
| 端口被占用 | 换一个 `--port`，或确认没有另一个 `fr-graph` 在监听 |
| 左栏「连接」栏目没有 `JAC` 行 | 该层的块是否带 `jacobian` 字段；Jacobian 依赖只在存在求导块时出现 |
| 路径跳转没有候选 | 当前层是否还有子系统；候选只列出可进入的下一层子系统 |
| 提示 `Graph web assets missing` | 源码开发先在 `packages/fly_ruler/graph` 执行 `just build`；安装发行 wheel 则应包含网页 |

## 相关页面

- [graph 实现](/dev/components/graph)：Python 服务、公开接口与扩展点
- [core 组件](/guide/components/core)：产物的编译与后端
- [开发者手册](/dev/)：分层与验证入口
