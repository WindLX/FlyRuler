# graph 实现：Python 服务与 Vue 画布

Graph 属于 `fly_ruler_std.runtime.graph`，使用 Starlette 路由与静态文件、Uvicorn HTTP 服务和 Typer CLI。Vue 3、Vue Flow、dagre 继续负责节点图与交互，网页随 Python wheel 和 sdist 分发。

## 架构原理

`core.artifacts.manifest` 定义当前 schema 8 / layout 2 的共用清单读取规则；完整运行产物加载继续递归校验全部文件，`core.artifacts.open(path).topology()` 则只沿依赖找到唯一系统拓扑并校验声明的大小与 SHA-256，不读取其它资产。构建搜索目录的自动发现位于 std Graph，而不进入 core 格式解释层。

`fly_ruler_std/runtime/graph/` 的模块分工：

| 文件          | 职责                                                  |
| ------------- | ----------------------------------------------------- |
| `source.py`   | 模型/路径输入、目录发现、启动时生成固定 JSON 快照     |
| `app.py`      | `/api/system` 领域路由，健康检查和静态托管复用 `_web` |
| `server.py`   | Graph公开入口，线程和监听生命周期复用 `_web`          |
| `cli.py`      | Typer 命令，输入错误转换为明确的非零退出码            |
| `__init__.py` | 仅导出 `GraphServer`、`serve` 和 `start`              |
| `_static/`    | 构建生成的网页，Git 不跟踪，Python 发行包含           |

选择 Python 服务是为了直接消费内存模型与统一安装；不再维护 Deno 后端、独立二进制或旧实现适配层。Starlette 处理 HTTP 基础设施，Uvicorn 运行服务，不引入 FastAPI 请求模型；`_web` 仅共享网页运行机制，不建立应用插件平台。

### 服务生命周期

`start(source, *, host="127.0.0.1", port=0, open_browser=True)` 先生成快照和检查资源，再绑定监听 socket；后台线程使用自己的 asyncio 循环运行 Uvicorn，就绪后返回 `GraphServer`。绑定或启动失败直接交回调用者，固定端口不重试。它不接管调用进程的信号或已有事件循环，可以在 Notebook 中使用。

`GraphServer.url` 给出实际访问地址，`close()` 等待服务退出并释放监听，可重复调用；上下文退出也调用 close。`serve` 使用同一套启动与关闭能力，默认端口 18001，阻塞等待并在 Ctrl+C 后返回，不执行 `sys.exit()`。后台线程随 Python 进程结束，不形成外部守护服务；浏览器打开失败保留服务并输出可访问 URL。

模型输入只在启动时访问 `model.program.system_ir` 并序列化，随后不再持有整个模型；磁盘输入同样固定为启动时快照，不监视文件变化。缺少网页时明确失败，不从网络下载或使用其它目录的旧构建。

前端在 `packages/fly_ruler/graph/src/`：

| 位置 | 职责 |
| --- | --- |
| `stores/systemStore.ts` | 把 `SystemData` 摊平成节点与边，维护选中、悬停、层级导航、面包屑候选与连接端点解析 |
| `stores/uiStore.ts` | 主题、界面状态、左右面板开合与宽度、栏目折叠、浮层提示队列与对话框 |
| `composables/useAutoLayout.ts` | 尺寸估算、dagre 布局、系统级端口成列与节点内端口重排 |
| `utils/path.ts` | 路径标签派生与跳转候选排序 |
| `utils/payload.ts` | 配置项的取值格式化与复合值判断 |
| `utils/nodeHighlight.ts` | 选中与关联元素的描边类 |
| `components/graph/` | Vue Flow 画布、四类节点组件、视图工具条与小地图 |
| `components/panels/` | 系统概览面板、栏目容器、面包屑导航与检视面板 |
| `components/base/` | 按钮、下拉、组合框、端口卡片与提示等基础组件 |
| `i18n/messages.ts` | `zh-CN` 与 `en-US` 两套文案，键按界面区域分组 |

### 节点与边的构建

`currentNodes` 为当前层的每个块、子系统与暴露端口各生成一个节点：块的节点 id 就是 IR 里的完整路径，节点类型取 `'block'`；`Jacobian`、`Effect`、`Expr` 这类合成块在「展开表达式节点」关闭时渲染成 `'expression'` 迷你节点。子系统节点的 id 是子系统路径，端口取该层的导出端口；暴露输入与输出的节点 id 分别是 `__in_<name>` 与 `__out_<name>`。

`blockSemanticKind(path, block)` 判定语义种类：`type_id === 'Jacobian'` 且有 `jacobian` 字段是 `jacobian`，`type_id === 'Effect'` 是 `effect`，`type_id === 'Expr'` 或合成路径是 `expr`，其余是 `block`。

`currentEdges` 把 IR 连接映射成边，把引用系统级输入输出的端点重定向到 `__in_` 与 `__out_` 节点；带 `jacobian` 的块另外补出两条虚拟输入边。`jacobianEntries` 为每个求导块生成 `output` 与 `wrt` 两条记录：从 `block.jacobian.output_path` 与 `wrt_path` 出发，沿「目标 → 源」的连接表回溯到真实信号源，边 id 形如 `jac_<序号>`，源端落在系统输入上时标为暴露输入。连接栏目里的 `I/O` 行与 `JAC` 行分别来自 `connectionEntries` 与 `jacobianEntries`。

### 自动布局与尺寸校正

`estimateNodeSize(node)` 给出布局用的估算尺寸：块与子系统宽 200px，高为标题区 58px（子系统再加 20px 统计行）加端口数乘 22px，下限 72px；表达式迷你节点宽 88px，高取 `max(30, 16 + max(输入数, 输出数) × 9)`；暴露端口固定 160 × 36。

`autoLayout(nodes, edges, overrides)` 先交给 `dagre.graphlib.Graph` 按 `rankdir: 'LR'` 排列语义节点，节点间距 90px、层级间距 120px；系统级输入与输出各排成一列贴在语义区域左右两侧，列与语义区相隔 120px；各端口纵向靠近相连 handle 的中位高度，发生重叠时才保留至少 10px 间隔，不要求全列等间距。随后在每个节点内部重排输入与输出行的顺序，让已连接的端口与对端节点的纵向次序一致，减少连线交叉；状态、离散状态与参数保持原有相对顺序。

`overrides` 是 `NodeSizeOverrides`，由画布渲染后用 Vue Flow 报告的 `dimensions` 生成：估算高度按端口行数线性推导，端口名或说明换行时真实卡片会更高，因此 `FlowCanvas.vue` 用实测尺寸再算一遍布局，让节点的落点与绘制结果一致。输入节点不会被就地修改，`autoLayout` 返回深拷贝后的新数组。

### 选中、高亮与联动

悬停与选中分开记录，`activeNodeId` 取 `hoveredNodeId ?? selectedNodeId`，边同理，因此鼠标移开后回到已选中的元素。`highlight` 由 `activeNodeId`、`activeEdgeId` 与当前层的边推导出自身、关联节点与关联边；`utils/nodeHighlight.ts` 的 `nodeHighlightClass(selected, related)` 把状态映射成主色或次级色描边类，四类节点组件共用同一个函数，边的高亮色由画布统一给出。

选中变化还会带动画布视图：目标已在可视区内时保持当前缩放，移出可视区才调用 `fitView` 把它带回视野，避免每次点选都抖动。`selectedBlock`、`selectedSubsystem`、`selectedExposedInput`、`selectedExposedOutput`、`selectedConnection`、`selectedJacobian` 决定检视面板显示哪一类详情；`resolvePortData(ref, role)` 把连接两端的引用解析成端口声明，宿主既可以是当前层的块，也可以是当前层的子系统（取其导出端口），`endpointPortData` 把它交给 `PortCard` 渲染。

层级导航由 `enterSubsystem`、`navigateToLevel(level)` 与 `reset` 完成：`pathStack` 记录当前层从根到叶的路径，概览面板的「返回上级」按钮与面包屑的每一段都只是 `navigateToLevel` 的不同参数。面包屑条目由 `breadcrumbEntries` 给出。路径跳转的候选来自 `collectPathOptions(root)`：它只递归收集各层子系统，`rankPathOptions(pathOptions, query, currentLevelPaths())` 按名称或完整路径前缀、叶子名前缀、首字母缩写、任意位置子串的顺序匹配，空查询列出当前层可进入的下一层子系统。

### 状态持久化

`uiStore` 把跨会话需要的部分写进 localStorage：主题取 `fr-graph-theme`，缺省跟随 `prefers-color-scheme`；左右面板宽度取 `fr-graph-left-panel-width` 与 `fr-graph-right-panel-width`，读取时夹到允许区间；栏目折叠状态取 `fr-graph-collapsed-sections`，键缺失或内容损坏时按全部展开处理；`i18n/index.ts` 从 `fr-graph-locale` 恢复界面语言。浮层提示在 4 秒后自动消失。

### 语义边界

- 只读拓扑：不触发编译、不写产物，不导入产物里的生成源码或 DLL。
- 路径保持 core 完整语义；表达式迷你节点不改变真实连接。
- 前端 IR 类型在 `src/types/system.ts`，由 `src/types/index.ts` 导出，不保留旧 server 类型转发路径。
- 默认仅本机监听，无认证；外网访问需由调用方明确选择地址与访问环境。

## 公开接口

Python 的 `source` 接受编译模型或 `str | Path`，必须显式提供；CLI 可省略路径，默认搜索当前目录的 `build/flyruler`。`fr-graph` 由 wheel 的 `[project.scripts]` 注册，直接启动与 `serve` 子命令均支持 `--artifact`、`--host`、`--port`、`--open-browser/--no-open-browser`。

| HTTP 路径         | 返回                                   |
| ----------------- | -------------------------------------- |
| `GET /api/health` | `{"status": "ok"}`                     |
| `GET /api/system` | 原有 `SystemData` JSON，无独立数值载荷 |
| 未知 `/api/*`     | 404，`{"detail": "Not found"}`         |
| `/`               | 包内首页                               |
| 静态文件路径      | 包内网页资源；缺失 JS/CSS 返回 404     |

来源路径只写启动日志，不为内存来源保留旧 health 路径字段。Python 接口见 [Graph API](/api/std/runtime/graph/index)。

## 描述渲染与布局

Graph 前端源码位于 `packages/fly_ruler/graph/`。`src/utils/description.ts` 配置 MarkdownIt 和 `@mdit/plugin-katex`，声明原文不做 HTML 预转义；HTML 由解析器生成，原生 HTML 输入关闭，KaTeX 使用 `trust: false`，保留 MathML 以供辅助技术读取。统一组件 `src/components/base/MarkdownDescription.vue` 用计算属性渲染文本，并管理段落、代码、表格和公式的局部滚动样式。组件默认限制内容高度为 144px，并用 ResizeObserver 检查实际溢出，为长说明显示带有 `aria-expanded` 和 `aria-controls` 的展开/收起按钮；文本、字体或侧栏宽度变化会重新测量，切换描述时恢复折叠。KaTeX 样式和字体随 Vite 产物打包，无需 CDN。支持的公式分隔符见[插件语法](https://mdit-plugins.github.io/katex.html)，数学信任与错误处理选项见[KaTeX 配置](https://katex.org/docs/options)。

默认值由共享 UI 的 `utils/payload.ts` 格式化：`inline_array` 只展示 `values`，保留标量、向量和矩阵形状；`external_array` 保持轻量摘要，不请求外置资源。`MetaCard` 对超过 12 个元素的数组使用原生 `details` 展开，摘要只包含前三个数值，存储身份、校验字段不作为默认值展示。Graph 和 Plot 复用相同规则。

Block 和 System 的描述分别来自检视面板与系统概览。`PortCard.vue` 通过共享 UI `MetaCard` 的 `description` 插槽接入同一渲染组件；共享卡片没有绑定 Markdown 依赖，未提供插槽的消费方继续显示文本。暴露端口的独立检视分支也复用相同组件。

`src/composables/useAutoLayout.ts` 先用 dagre 布置语义节点，再把系统输入、输出放在语义区域两侧。系统端口的目标中心高度取相连 handle 高度的中位数；普通节点按端口行估算 handle 位置，紧凑节点使用其等分 handle 位置，并按实际测量高度校正。多连接端口的排序同样使用中位高度，避免由最后一条连接决定顺序。

对于按目标高度排序的一列端口，设目标顶边为 $t_i$，实际顶边为 $y_i$，节点高度为 $h_i$，最小间距为 $g$。布局求解：

$$
\min_{y_1,\ldots,y_n}\sum_{i=1}^n(y_i-t_i)^2,
\qquad y_{i+1}\ge y_i+h_i+g.
$$

令 $o_i=\sum_{j<i}(h_j+g)$，$z_i=y_i-o_i$，$a_i=t_i-o_i$，约束便转化为 $z_{i+1}\ge z_i$。代码用相邻违反合并算法（PAV）维护连续组：相邻组的均值不满足单调性时合并，最终令组内 $z_i$ 等于该组 $a_i$ 的均值，再加回 $o_i$。无冲突的端口保持目标位置，拥挤的一组端口通过最小平方偏移让位；不要求全列等间距。最后在端口顺序调整后重新对齐系统端口。

相关回归位于 `tests/frontend/description_test.ts`、`tests/frontend/auto_layout_test.ts` 和 `tests/browser/descriptions.spec.ts`。Graph 前端的验证入口：

```bash
cd packages/fly_ruler/graph
just check
just test
pnpm exec playwright install chromium
just test-browser
just build
```

浏览器回归覆盖窄侧栏与深浅主题中的复杂长描述、矩阵、长公式、代码块、端口与嵌套系统，以及真实分支节点的端口高度和自然间距。

## 扩展点

修改产物格式时同时维护 core 共用清单规则与拓扑读取回归；不要在 Graph 重新实现清单规范。修改 HTTP、生命周期或 CLI 时从 std Graph 模块入手，回归入口为 `tests/std/runtime/graph/`。前端节点、布局、导航、检视面板与持久化仍由现有 stores、composables、components 管理，行为回归在 `graph/tests/frontend/`，浏览器回归在 `graph/tests/browser/`。

## 构建与验证

Graph 前端目录的 `just check/test/build/test-browser` 分别执行静态检查、Node/Vitest 回归、网页构建及 Playwright 交互回归。`just build` 构建 dist 后完整替换 Python 的 `_static` 目录，避免收录残留文件。Python 服务测试由包的 std 测试入口执行。包的完整 Python 测试与教学示例入口依赖 `build-graph`，浏览器测试依赖前端 `build`，因此干净源码树会先准备网页，不依赖上一次构建留下的资源。窄测可执行 `just build-graph test-python-one tests/std/runtime/graph`。

根 `just build` 先准备网页，再构建 Python wheel；`build_backend.py` 在标准 wheel/sdist 构建前检查资源，Rust/Python 实际打包仍交给 Maturin。editable 开发安装可先完成，启动网页前必须准备资源。发行 CI 只构建一次网页，各平台 wheel 与 sdist 下载并收录同一份资源；Graph 不再产生独立 Release 附件，Plot 同样随 Python 包分发，两端资源由共用准备器处理。

## 相关页面

- [Graph 使用指南](/guide/components/graph)：Python、CLI 和网页操作
- [std 实现](/dev/components/std)：运行时工具归属
- [core 产物与编译](/dev/components/core)：清单生成与完整运行产物加载

共用网页生命周期位于 `fly_ruler_std.runtime._web`，Graph 的 server/app 模块只接入拓扑快照与领域路由；Plot 复用同一监听、就绪、关闭和静态托管实现。
