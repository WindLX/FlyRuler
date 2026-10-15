# graph 实现：Deno 服务与 Vue 画布

`graph` 是 Deno + TypeScript + Vue 3 应用，发行名 `fr-graph`，`deno compile` 之后是单文件可执行程序：同一个进程里跑 Hono 服务并托管前端 `dist/`，浏览器里的节点图由 Vue Flow 渲染、dagre 布局。这页说明两个目录各自负责什么、对外暴露哪些接口，以及改动时先跑哪些验证。

## 架构原理

```mermaid
flowchart LR
    cli["server/cli.ts<br/>cliffy CLI，默认子命令 serve"]
    app["server/app.ts<br/>Hono 路由、静态托管、错误响应"]
    data["server/data.ts<br/>清单发现、依赖遍历、校验和"]
    dist["dist/<br/>前端构建产物"]
    store["src/stores/systemStore.ts<br/>SystemData → 节点、边、选中与导航"]
    layout["src/composables/useAutoLayout.ts<br/>dagre 横向布局与端口重排"]
    canvas["src/components/graph/<br/>Vue Flow 画布与交互"]
    panels["src/components/panels/<br/>概览、面包屑与检视面板"]
    cli --> app
    app --> data
    app --> dist
    dist --> store
    store --> layout
    layout --> canvas
    store --> panels
    canvas --> store
```

后端在 `packages/fly_ruler/graph/server/`：

- `cli.ts` 用 `@cliffy/command` 定义 `fr-graph`，把 `serve` 注册为默认子命令，解析 `--artifact`、`--host`、`--port` 后交给 `Deno.serve`，并监听 `SIGINT` 与 `SIGTERM` 做优雅退出；`--artifact` 缺省时取 `resolve(Deno.cwd(), "build", "flyruler")`。
- `app.ts` 的 `createGraphApplication({artifactPath, rootDir, host, port})` 建 Hono 应用，注册 `/api/health` 与 `/api/system`，再挂 `dist/` 静态文件与 SPA 回退；返回值是 `{app, artifactPath, close}`，其中 `artifactPath` 是实际选中的产物路径，用于在启动日志和健康检查里暴露自动选择的结果。
- `data.ts` 的 `createSystemAccess(artifactPath)` 负责产物发现与校验：路径是文件就当清单，是目录时先看 `manifest.json`、再看 `system/manifest.json`，两者都没有就迭代遍历整棵目录树，比较各清单的 mtime，选出最新的受支持 schema 清单（当前兼容 2/3/4/5）；随后沿 `dependencies` 逐级前进，直到遇到 `kind === "system"` 的清单。系统 IR 的位置写成 `system_ir.path`，用 `resolve(dirname(manifestPath), path)` 解析，因此可以指向产物目录之外。

校验有三道：清单本身的 `schema_version` 必须落在受支持集合 2/3/4/5 内；进入系统清单时 `kind === "system"`；`system_ir.json` 的原文做 SHA-256，与清单里的 `files.system_ir.checksum` 比对。system IR 的 schema 是 `"fly-ruler.system-ir"`，类型定义集中在 `server/schema.ts` 的 `SystemData`、`BlockData`、`PortDecl`、`PortIr`、`ResourceMeta` 与 `ConnectionData`；`server/data.ts` 与 `src/types/index.ts` 都从它再导出，前后端因此共用同一份定义。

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

- **服务只读产物**：不触发编译，不写入产物目录；产物格式的生成方在 `fly_ruler_core`。
- **浏览器不接收载荷**：只有 `system_ir.json` 进入前端，可执行计划与外部数值载荷不随 `SystemData` 一起下发。
- **schema 校验不依赖第三方校验库**：版本与种类用显式比较，摘要用 `crypto.subtle.digest`；`deno.jsonc` 的 imports 固定服务端依赖和前端回归所需的 dagre、MarkdownIt、KaTeX 插件，浏览器依赖同时声明在 `package.json`。
- **服务端类型与前端类型同步**：IR 字段由 `server/schema.ts` 声明，`src/types/index.ts` 复用该契约，`server/data.ts` 负责读取。
- **端口与连接路径保持 core 的完整路径语义**：路径标签由 `src/utils/path.ts` 派生，展示时不改变真实连接关系；画布上的迷你节点只是折叠了求导块与表达式块的细节，不改变真实连接。
- **两侧文案同步**：新增界面文案同时补 `zh-CN` 与 `en-US`。

## 公开接口

命令行入口是 `fr-graph`：

| 名称 | 默认值 | 说明 |
| --- | --- | --- |
| `serve` | 默认子命令 | 启动服务并托管前端 |
| `--artifact <path>` | 无默认值；缺省取进程工作目录下的 `build/flyruler` | 产物、清单或构建目录；构建目录按清单 mtime 选最新产物 |
| `--host <host>` | `127.0.0.1` | 监听地址 |
| `--port <port>` | `18001` | 监听端口 |
| `--help` | — | 打印帮助 |
| `--version` | — | 打印 `packages/fly_ruler/graph/version.json` 里的版本 |

HTTP 接口在 `server/app.ts` 注册，JSON 错误统一是 `{"detail": "…"}`，状态码取错误上的 `statusCode`，缺省 500：

| 路由 | 方法 | 响应 |
| --- | --- | --- |
| `/api/health` | GET | `{"status": "ok", "artifact": "…", "system": "…"}`，`artifact` 是选中清单所在目录，`system` 是系统产物根目录 |
| `/api/system` | GET | 完整 `SystemData` |
| 其余路径 | GET | `dist/` 下的静态文件，目录取其中的 `index.html` |
| 未命中的非 API 路径 | GET | 回退 `dist/index.html`，交给前端路由 |
| 未命中的 `/api/` 路径 | GET | 404 加 `{"detail": "Not found"}` |

数据契约由三部分决定：清单的 `schema_version` 与 `kind`；`SystemData` 的 `schema`、`name`、可选 `description`、`blocks`、`connections`、`system_inputs`、`system_outputs`、`resources`、`subsystems`；每个块的可选 `description`、`config`、`inputs`、`outputs`、`states`、`discrete_states`、`params`、`output_exprs`、`dynamics`、`next_step`、`constraints`、`effects` 与可选 `jacobian`。`subsystems` 递归嵌套，前端据此分层；`jacobian` 的 `output_path`、`wrt_path`、`output_dim`、`wrt_dim`、`output_manifold`、`wrt_manifold`、`result_path` 与 `scope_path` 直接决定画布上的虚拟边与检视面板的求导元数据。

## 独立 Graph 的描述渲染与布局

独立 Graph 的源码位于 `packages/fly_ruler/graph/`。`src/utils/description.ts` 配置 MarkdownIt 和 `@mdit/plugin-katex`，声明原文不做 HTML 预转义；HTML 由解析器生成，原生 HTML 输入关闭，KaTeX 使用 `trust: false`，保留 MathML 以供辅助技术读取。统一组件 `src/components/base/MarkdownDescription.vue` 用计算属性渲染文本，并管理段落、代码、表格和公式的局部滚动样式。组件默认限制内容高度为 144px，并用 ResizeObserver 检查实际溢出，为长说明显示带有 `aria-expanded` 和 `aria-controls` 的展开/收起按钮；文本、字体或侧栏宽度变化会重新测量，切换描述时恢复折叠。KaTeX 样式和字体随 Vite 产物打包，无需 CDN。支持的公式分隔符见[插件语法](https://mdit-plugins.github.io/katex.html)，数学信任与错误处理选项见[KaTeX 配置](https://katex.org/docs/options)。

Block 和 System 的描述分别来自检视面板与系统概览。`PortCard.vue` 通过共享 UI `MetaCard` 的 `description` 插槽接入同一渲染组件；共享卡片没有绑定 Markdown 依赖，未提供插槽的消费方继续显示文本。暴露端口的独立检视分支也复用相同组件。

`src/composables/useAutoLayout.ts` 先用 dagre 布置语义节点，再把系统输入、输出放在语义区域两侧。系统端口的目标中心高度取相连 handle 高度的中位数；普通节点按端口行估算 handle 位置，紧凑节点使用其等分 handle 位置，并按实际测量高度校正。多连接端口的排序同样使用中位高度，避免由最后一条连接决定顺序。

对于按目标高度排序的一列端口，设目标顶边为 $t_i$，实际顶边为 $y_i$，节点高度为 $h_i$，最小间距为 $g$。布局求解：

$$
\min_{y_1,\ldots,y_n}\sum_{i=1}^n(y_i-t_i)^2,
\qquad y_{i+1}\ge y_i+h_i+g.
$$

令 $o_i=\sum_{j<i}(h_j+g)$，$z_i=y_i-o_i$，$a_i=t_i-o_i$，约束便转化为 $z_{i+1}\ge z_i$。代码用相邻违反合并算法（PAV）维护连续组：相邻组的均值不满足单调性时合并，最终令组内 $z_i$ 等于该组 $a_i$ 的均值，再加回 $o_i$。无冲突的端口保持目标位置，拥挤的一组端口通过最小平方偏移让位；不要求全列等间距。最后在端口顺序调整后重新对齐系统端口。

相关回归位于 `tests/frontend/description_test.ts`、`tests/frontend/auto_layout_test.ts` 和 `tests/browser/descriptions.spec.ts`。独立 Graph 的验证入口：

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

| 改动目标与源码位置 | 首先验证 |
| --- | --- |
| **产物发现、依赖遍历与校验**：`packages/fly_ruler/graph/server/data.ts` | `deno test --allow-read --allow-write --allow-env tests/server/data_test.ts` |
| **HTTP 路由、静态托管与错误响应**：`packages/fly_ruler/graph/server/app.ts` | `deno test --allow-read --allow-write --allow-env tests/server/app_test.ts` |
| **CLI 子命令、选项与默认值**：`packages/fly_ruler/graph/server/cli.ts` | `deno check server/cli.ts` 与 `deno task test` |
| **节点与边的构建、选中与层级导航**：`packages/fly_ruler/graph/src/stores/systemStore.ts` | `deno test --allow-read --allow-write --allow-env tests/frontend/system_store_test.ts` |
| **自动布局、尺寸估算与端口重排**：`packages/fly_ruler/graph/src/composables/useAutoLayout.ts` | `deno test --allow-read --allow-write --allow-env tests/frontend/auto_layout_test.ts` |
| **路径标签与跳转候选排序**：`packages/fly_ruler/graph/src/utils/path.ts` | `deno test --allow-read --allow-write --allow-env tests/frontend/path_test.ts` |
| **选中与关联元素的描边**：`packages/fly_ruler/graph/src/utils/nodeHighlight.ts` 与 `src/components/graph/` | `deno test --allow-read --allow-write --allow-env tests/frontend/node_highlight_test.ts` |
| **端口卡片与检视面板字段**：`packages/fly_ruler/graph/src/components/base/PortCard.vue` 与 `src/components/panels/InspectorPanel.vue` | `deno test --allow-read --allow-write --allow-env tests/frontend/node_highlight_test.ts` 与 `pnpm exec vue-tsc -b` |
| **概览面板、栏目折叠与面板宽度**：`packages/fly_ruler/graph/src/components/panels/SystemOverviewPanel.vue` 与 `src/stores/uiStore.ts` | `deno test --allow-read --allow-write --allow-env tests/frontend/ui_store_test.ts` |
| **画布与交互组件**：`packages/fly_ruler/graph/src/components/graph/` | `pnpm exec vue-tsc -b` 与浏览器里的手工检查 |
| **两种语言的界面文案**：`packages/fly_ruler/graph/src/i18n/messages.ts` | `pnpm exec vue-tsc -b` 与两种语言的界面检查 |
| **产物格式或 schema 版本**：属于 `fly_ruler_core` 的实现变更，先在那里落地，再同步 `packages/fly_ruler/graph/server/data.ts` 与 `src/types/index.ts` | core 侧回归与 `deno task test` |

## 验证

开发目录的 npm 依赖由 pnpm 管理，`deno.jsonc` 使用 `nodeModulesDir: "manual"`，避免 Deno 自动安装覆盖 Node CLI 链接，导致 Playwright 的运行器与测试文件加载两份模块。`deno.runtime.jsonc` 用于独立构建的干净 staging，不共用开发依赖目录。

命令来自 `packages/fly_ruler/graph/justfile`；在该目录下执行：

| 命令 | 覆盖范围 |
| --- | --- |
| `just check` | 依次执行 `pnpm format:check`、`pnpm lint`、`pnpm exec vue-tsc -b`、`deno fmt --check server tests`、`deno task lint`、`deno check server/cli.ts` |
| `just test` | `deno task test`，即 `deno test --allow-read --allow-write --allow-env tests/frontend/ tests/server/` |
| `just fmt` | `pnpm format` 与 `deno fmt server tests` |
| `just build` | 先 `pnpm build`，再在干净 staging 中执行 `deno compile` |
| `just test-browser` | Playwright 核验描述渲染、折叠与真实节点布局 |
| `just pre-commit` | 依次执行 `check`、`test`、`build`、`test-browser` |
| `just dev-server` | 开发模式的 Deno API，`packages/fly_ruler/graph/justfile` 把参数转给 `deno task dev`，例如 `deno task dev serve --artifact test_data/artifact` |
| `just dev-web` | 开发模式的 Vite 前端，`/api` 代理到后端 |

`deno.jsonc` 的 tasks 提供 `dev`、`test`、`lint`、`compile`、`compile:linux`、`compile:windows`、`build`、`preview`、`clean`；`just check` 通过 `deno task lint` 调服务端 lint，`deno fmt --check` 与 `deno check` 仍由 `just check` 直接调用。

`tests/server/data_test.ts` 覆盖直接清单、经 plan、backend、native、project 清单找到系统产物、构建目录下按 mtime 选最新产物，以及显式指向旧 schema 时的报错；`tests/server/app_test.ts` 覆盖 `/api/health` 与 `/api/system`；`tests/frontend/system_store_test.ts` 覆盖 SO3 存储表示、Jacobian 节点与依赖、Effect 节点与 Expr 节点的区分、面包屑取叶子名；`tests/frontend/auto_layout_test.ts` 覆盖尺寸估算与端口重排；`tests/frontend/path_test.ts` 覆盖路径标签与跳转候选排序；`tests/frontend/ui_store_test.ts` 覆盖面板状态与栏目折叠的持久化；`tests/frontend/node_highlight_test.ts` 覆盖高亮类的映射、四类节点组件对它的使用，以及连接端点经块与子系统导出端口的解析。新增接口时同步前端的调用点与 `packages/fly_ruler/graph/README.md`。

## 相关页面

- [graph 组件](../../guide/components/graph.md)：用途、安装、使用范式与排障
- [API 参考](../../api/index.md)：覆盖八个 Python 包（`fly_ruler_core`、`fly_ruler_std`、四个模型包与两个桥接包）的公开签名；graph 是 Deno 程序，接口以上面的 CLI 与 HTTP 表为准
- [开发者手册](../index.md)：分层与验证入口
