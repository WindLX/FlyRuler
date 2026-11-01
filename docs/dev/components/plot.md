# plot 实现：Deno 服务与 ECharts 前端

`fr-plot` 是一个 Deno 单进程应用：同一个进程注册 HTTP 与 SSE 接口、托管已经构建好的前端 `dist/`，并在编译后打包成单文件可执行程序。这页说明服务端各文件的分工、对外暴露的 CLI 与 HTTP 接口、记录与编译产物的关联方式，以及改动某一处时要动哪些文件、跑哪些验证。使用方式见[plot 组件](../../guide/components/plot.md)，脚本契约见[脚本 API](plot-script-api.md)。

## 架构原理

代码集中在 `packages/fly_ruler/plot/`，服务端在 `server/`，前端在 `src/`：

```text
packages/fly_ruler/plot/
├── server/
│   ├── cli.ts        Cliffy CLI：默认子命令 serve，另有 cache clear
│   ├── app.ts        Hono 应用：API 路由、SSE、静态资源与 SPA 回退
│   ├── schema.ts     HTTP 边界的 zod 契约：请求体、响应体与错误体
│   ├── data.ts       DuckDB 查询：数据集列表、结构、曲线数据、变量树
│   ├── artifact.ts   编译产物定位、IR 读取与列到端口的匹配
│   ├── workspace.ts  工作区快照的读写（zod 校验）
│   ├── script.ts     外部 Deno 的类型检查、子进程执行与超时
│   ├── view.ts       按当前目录解析视图里的缺失引用
│   ├── export.ts     生成 Matplotlib Python 导出目录
│   ├── watch.ts      数据目录递归监听
│   └── cache.ts      平台缓存目录与清理
├── src/              Vue 3 + Pinia + ECharts 前端
│   ├── api/client.ts 调 /api/* 的封装
│   ├── stores/       catalog、chart、series、ui、artifact、template 六个 store
│   ├── components/   workspace（工作台）与 inspector（检查器）两组组件
│   ├── types/        前后端共享类型与视图 schema
│   └── composables/  useCatalogSync、usePlotView 等编排逻辑
└── tests/server/     Deno 服务端用例
```

`packages/fly_ruler/ui/` 是 graph 与 plot 共用的源码包：设计 token、基础组件（按钮、下拉、对话框、空状态、轻提示、面板分区与拖拽把手）与 `useUiChrome` store 工厂放在这里，两端通过 Vite alias `@ui` 直接编译同一份源码。plot 的 `src/style.css` 只保留本工具特有的规则，其余用相对路径 `@import '../../ui/src/tokens.css'` 与 `'../../ui/src/ui.css'` 引入，并用 `@source '../../ui/src'` 让 Tailwind 扫描共享组件的类名。共享层只服务浏览器构建，`just build` 的运行时 staging 只复制 `server/`、`dist/`、`examples/` 与 `src/types/`，因此 `src/types/` 不与共享层发生导入关系。

`server/cli.ts` 解析参数并启动 `Deno.serve`，把 `createPlotApplication({ dataDir, rootDir, host, port, dev, artifact, scriptTimeout })` 返回的应用交给运行时；目录监听也在这一层，用 `Deno.watchFs(dataDir, { recursive: true })` 递归监视变化。`server/app.ts` 建 Hono 实例，挂 API 路由、SSE 与静态文件中间件，`broadcast` 只向已连接的 SSE 客户端推事件。`server/data.ts` 用 `@duckdb/node-api` 在 Parquet 上直接查询，不把整份数据读进内存，并按列名构建变量树。`server/workspace.ts` 把当前视图快照写到缓存目录。旧模板文件保留，但不提供模板管理功能。

`deno.jsonc` 固定了 `hono`、`zod`、`@duckdb/node-api`、`@std/*` 与 `@cliffy/command` 的来源，任务用 `deno task` 调用；前端依赖与脚本在 `package.json`，构建走 Vite。

### 语义边界

- **数据目录递归发现**：sourceId 是包含扩展名、以 `/` 分隔的相对路径，结构查询使用 query 参数；Parquet 与 metadata 都参与监听。路径解析拒绝越界与指向数据目录外的符号链接。
- **列名即语义**：变量树由 `buildVariableTree` 按 `category:path` 与 `category:path[index]` 解析列名，没有 `:` 的列与 `batch`、`step`、`time` 三个系统列被跳过。plot 不依赖 std 的 `Loader` 还原路径，只要求列名符合记录侧的命名规则。
- **元数据可选**：同目录的 `<stem>_metadata.json` 存在就随数据集一起返回，缺失不影响列结构与出图；带 `compiled_model` 的记录额外提供 `artifact_key`、`backend` 与 `execution_order`。
- **只读数据**：服务不改写 Parquet 与元数据，自动快照写入平台缓存目录，显式导出写入用户指定目录；脚本编辑保存仅写回 CLI 关联目录内登记的文件。
- **工作区按数据目录隔离**：`workspaceId` 取数据目录绝对路径的 SHA-1 前 12 位，同一台机器上不同数据目录各有自己的快照。
- **降采样在服务端完成**：`queryData` 按 `max_points` 用 `row_number()` 抽稀，返回的 `points` 与 `stats` 都是抽稀后的结果。
- **错误一律 4xx 加 `{ detail }`**：缺参数、zod 校验失败与非法 JSON 都是 400，未知数据源或脚本文件是 404，文件修订冲突是 409，只有未预期的服务端故障才是 500；`--dev` 时响应额外带 `stack`。

## 公开接口

### 命令行

| 命令或选项 | 默认值 | 说明 |
| --- | --- | --- |
| `fr-plot` | 子命令 `serve` | 不带子命令时等价于 `fr-plot serve` |
| `--data-dir` | 无默认值；依次取 `--data-dir`、环境变量 `DATA_DIR`、字面量 `results` | 数据目录，相对当前工作目录解析 |
| `--script` | 无 | 默认导出 PlotScript 的本地 TS 文件，由外部 Deno 子进程执行 |
| `--artifact` | 无 | 编译产物根目录，用于把记录关联到模型端口；缺省从数据目录推导 |
| `--script-timeout` | `60000` | 单次脚本运行的超时毫秒数，超时杀子进程并在响应里标出 |
| `--host` | `127.0.0.1` | 监听地址 |
| `--port` | `18000` | 监听端口 |
| `--dev` | `false` | 开发模式：静态资源加 `Cache-Control: no-store`，HTTP 错误响应附带 `stack`（生产模式只回 `detail`）；不改变前端资源来源，热更新由 Vite dev server 提供 |
| `fr-plot script init <目录>` | 无 | 离线写出与当前二进制同源的类型、示例和检查配置；遇同名文件拒绝覆盖 |
| `fr-plot cache clear` |  | 清空缓存目录并打印 `Cache cleared: <path> (<removed> items)` |
| `fr-plot --version`、`fr-plot --help` |  | Cliffy 内置，版本号来自 `packages/fly_ruler/plot/version.json` |

数据目录不存在时服务照常启动，只在标准输出打印一行提示，并按两秒间隔等待目录出现；目录出现后立即让客户端重扫一次目录。这条路径由 `packages/fly_ruler/plot/server/watch.ts` 的 `watchCatalog` 实现，回归用例见 `packages/fly_ruler/plot/tests/server/watch_test.ts`。

前端开发需要两个进程：`just dev-server` 起 Deno 服务（默认 `18000`），`just dev-web` 起 Vite dev server（默认 `http://localhost:5173`）；`packages/fly_ruler/plot/vite.config.ts` 把 `/api` 代理到 `http://127.0.0.1:18000`。

### HTTP 端点

| 方法与路径 | 成功响应 | 失败语义 |
| --- | --- | --- |
| `GET /api/health` | `{ status, data_dir }` | — |
| `GET /api/catalog` | 数据集数组，每项含 `id`、`name`、`size` 与可选 `metadata` | — |
| `GET /api/catalog/structure?sourceId=...` | `batches`、`batchStarts`、`time_range`、`variables`、`columns` | 缺 `sourceId` 400；未知数据源 404 |
| `POST /api/series/query` | `{ series }`，按 `selections`、`timeRange`、`maxPoints` 抽稀 | 请求体不合法 400 |
| `GET /api/artifact?sourceId=...` | `{ status, root?, manifestPath?, systemIrPath?, backendKey?, systemKey?, warnings }`，未命中时定位字段整体省略 | 缺 `sourceId` 400；未知数据源 404 |
| `GET /api/artifact/ports?sourceId=...` | `{ ports, columns }`，`columns[列名] = { portPath, component, confidence }` | 同上；产物不可用时返回空的 `ports` 与 `columns` |
| `GET /api/workspace` | `{ view, warnings }`，不存在时 `view` 为 `null` | — |
| `PUT /api/workspace` | 保存结果 | 视图不合法 400 |
| `GET /api/script/startup` | `{ path, result?, error?, stdout, stderr, exitCode, durationMs, timeout }` | 启动脚本失败时带 `error`，端点本身仍 200 |
| `POST /api/script/run` | 同一结构；脚本非零退出仍是 200，`exitCode` 反映结果 | 缺 `path` 400；脚本不存在 404 |
| `POST /api/view/resolve` | `{ view, warnings }` | 视图不合法 400 |
| `POST /api/export/python` | 导出结果（目录、文件清单） | 请求体不合法 400 |
| `GET /api/script/types`、`GET /api/script/example` | 类型声明与示例源码 | — |
| `DELETE /api/cache` | `{ status, message, path, removed }` | — |
| `GET /api/events` | SSE；先收到 `connected`，变化时推 `{ type: "catalogChanged", sources }` | — |
| `GET /api/files` | 与 `GET /api/catalog` 同数据，旧端点 | — |
| `GET /api/structure?filename=...` | 单文件结构，`filename` 用完整相对路径 | 缺 `filename` 400 |
| `POST /api/data` | 旧端点，按 `filename`、`batch_idx`、`columns`、`t_start`、`t_end`、`max_points` 查询 | 请求体不合法 400 |

`POST /api/series/query` 的 `maxPoints` 省略时，服务端按 `max_points` 默认值抽稀；`GET`/`PUT /api/workspace` 的工作区快照 schema 也用同一个默认值。两处取值都来自 `packages/fly_ruler/plot/src/types/index.ts` 的 `DEFAULT_MAX_POINTS`（1600），排查点数差异时先确认调用方是否显式传值。

> [!NOTE]
>
> 这里的 CLI 与 HTTP schema 就是 plot 的公开签名，事实源是 `packages/fly_ruler/plot/server/cli.ts` 与 `packages/fly_ruler/plot/server/app.ts`，边界校验的 zod 定义在 `packages/fly_ruler/plot/server/schema.ts`。
>
> `docs/api/` 同时收录 Python docstring 参考与[Plot 脚本 TypeScript 参考](../../api/plot/)。Plot 参考从共享类型的 AST/JSDoc 自动生成；CLI 与 HTTP 行为见开发者手册的公开接口章节。

改动端点时同步 `packages/fly_ruler/plot/src/types/index.ts`，它同时被前端 store 与服务端校验后的返回值使用。

### 统一视图与执行

`PlotView` 包含 `version: 1`、`runs`、`charts`、`syncCharts`、`maxPoints` 与 `missing`，另可选带 `theme`、`leftPanelOpen`、`rightPanelOpen` 与 `artifactRoots`。每个 run 保存 `sourceId`、`batch`、`name`、`color`、`time`；面板沿用 ChartModel 栅格坐标与 curveStyles，并记录 linked、轴标题/范围、图例。曲线键是 JSON 元组 `[sourceId, batch, column]`，避免路径和变量中的分隔符冲突。版本必须显式给出；重复轨迹/面板/曲线、无所属轨迹的曲线及非法轴范围均拒绝。字段与默认值的完整清单见[脚本 API](plot-script-api.md)。

`src/types/view.ts` 是共用结构校验，`server/view.ts` 按当前 catalog 解析引用。缺失默认警告并跳过，严格模式整体失败；GUI 的 `usePlotView` 在准备完所有结构后同一轮应用候选视图。加载状态、曲线缓存和脚本原文件均不写入快照。

`PlotScript` 接收 `PlotContext`（dataDir 与 sources），默认导出函数返回 PlotView 或 Promise。`server/script.ts` 先调用外部 `deno check`，再用新子进程执行本地模块图，通过独立结果文件取回 JSON，console 输出不污染结果；单次运行默认 60 秒超时，`stdout`/`stderr` 各截断 4096 字节后随响应回传。编辑器类型提示来自共享类型事实源。编译产物包含类型和示例，启动程序允许执行外部 Deno，用户不必安装前端依赖。

显示时间遵循 `t_display = t_raw - anchor + offset`。start 的 anchor 是该 batch 完整数据的 min(time)，event 为脚本显式时刻，raw 为零；Python 使用相同规则。时间范围存数值坐标，联动只传播 x 范围和游标，不连接 y 轴。每个面板可单独退出。

`watchCatalog` 递归监听并按 source 合并变化。前端刷新所有受影响的已加载结构；series store 捕获请求的窗口、点数与 source 修订号，失效删除该 source 的所有窗口缓存，旧修订响应不写回。缺失引用保留在当前 GUI 配置中供提示与重新出现时刷新，但不查询不存在的曲线；新增文件只更新 catalog。

Python 导出由 `server/export.ts` 直接生成，不调用 Python 或 Deno 子进程。运行生成代码时才需要 PyArrow/Matplotlib。默认相对引用数据，携带模式按所用 source 去重复制完整文件；Python 从完整数据计算时间、用 GridSpec 映射 12 列布局，应用 x/y 范围但不裁剪点列。

### 记录与编译产物的关联

记录侧只写出 `artifact_key`、`backend` 与 `execution_order`，不写出产物路径，所以要靠扫描产物目录把两者接起来。`server/artifact.ts` 的解析顺序是：

1. 产物根按优先级取请求的 `root` 查询参数、已保存工作区里的 `artifactRoots[sourceId]`、CLI 的 `--artifact`，再按「数据源同级 `artifacts`」约定沿着该记录所在目录向上最多 3 层寻找 `artifacts` 目录，最后从数据目录推导（依次尝试 `<dataDir>/artifacts`、`../artifacts`、`../../artifacts` 与 `<cwd>/build/flyruler`）。
2. 在根下递归查找 `manifest.json`（深度上限 6，跳过 `node_modules`），挑出 `key` 等于记录 `artifact_key` 的那份；同一键有多个时取修改时间最新的。
3. 沿 manifest 的 `dependencies` 相对路径向上找 `kind` 为 `system` 或 `bundle` 的清单，两种常见布局都支持：`programs/<backend>/<key>/` 与 `backends/<backend>/<key>/`。
4. 读该清单 `files.system_ir.path` 指向的 IR，声明了 `checksum` 时校验原始文本的 SHA-256；不匹配则整条关联降为 `inferred` 并把原因写进 `warnings`。

关联状态有三档：`exact`（唯一命中且校验通过）、`inferred`（只能靠 `backend` 与维数推断，或校验和不匹配）、`unlinked`（找不到产物根或没有 `artifact_key`），界面在数据源卡片上用图标与文字标出，不静默猜测。

列到端口的匹配在 `matchColumnsToPorts`：先把列名的类别映射到候选端口类别（`x` → `state`、`xd` → `dstate`、`u` → `system_input` 与 `input`、`y` → `system_output` 与 `output`、`p` → `param`、`effect` → `effect`），再依次尝试「短名或归一化路径相等」判为 `exact`、「去掉 owner 前缀后的短名相等」判为 `exact`、「类别相符且宿端口唯一」判为 `inferred`；都不满足时该列不写入 `columns`，界面显示未关联模型。同名系统输出无法用 `execution_order` 消歧时宁可不给匹配。匹配结果里的 `component` 是端口所属的编译单元路径（端口路径 `owner::port` 去掉短名，例如 `Root.plant`；系统级端口是 `Root`）。

真实 IR 里的 `effects` 与 `effect_output_paths` 目前为空，`representation` 也不在记录侧输出，所以 `effect` 类别的端口匹配与流形表示只在合成用例中覆盖。

## 扩展点

路径相对仓库根：

| 改动目标与源码位置 | 首先验证 |
| --- | --- |
| **新增或修改 HTTP 端点**：`packages/fly_ruler/plot/server/app.ts`、`packages/fly_ruler/plot/server/schema.ts`、`packages/fly_ruler/plot/server/data.ts` | `deno task test` 里的 `tests/server/app_test.ts` |
| **变量树与列名解析**：`packages/fly_ruler/plot/server/data.ts` 的 `buildVariableTree` | `tests/server/app_test.ts` 对 `effect` 类别与结构返回的用例 |
| **产物定位、IR 读取与列到端口匹配**：`packages/fly_ruler/plot/server/artifact.ts` | `tests/server/artifact_test.ts`（三档状态、校验和失败、两种目录布局、`--artifact` 覆盖、真实记录的列匹配） |
| **CLI 选项与子命令**：`packages/fly_ruler/plot/server/cli.ts` | `deno check server/cli.ts`（在 `packages/fly_ruler/plot` 下运行，属于 `just check` 的一步） |
| **缓存目录与清理**：`packages/fly_ruler/plot/server/cache.ts` | `tests/server/cache_test.ts` |
| **工作区快照 schema 与旧格式检测**：`packages/fly_ruler/plot/server/workspace.ts`、`packages/fly_ruler/plot/src/types/index.ts` | `tests/server/workspace_test.ts` |
| **脚本检查、执行与超时**：`packages/fly_ruler/plot/server/script.ts` | `tests/server/script_test.ts` |
| **目录监听与 SSE 广播**：`packages/fly_ruler/plot/server/cli.ts` 的 `Deno.watchFs`、`packages/fly_ruler/plot/server/app.ts` 的 `broadcast` | 启动服务后改动子目录 `.parquet` 或 `_metadata.json`，观察 `GET /api/events` 是否收到 `catalogChanged` |
| **图表渲染与交互**：`packages/fly_ruler/plot/src/components/workspace/`、`packages/fly_ruler/plot/src/components/inspector/` | `pnpm test:unit`，用例在 `src/components/workspace/WorkspaceLayout.test.ts` |
| **前端状态与查询编排**：`packages/fly_ruler/plot/src/stores/`、`packages/fly_ruler/plot/src/api/client.ts` | `pnpm test:unit` 与手工加载一个数据集 |
| **共享 token、基础组件与面板 store**：`packages/fly_ruler/ui/src/` | 两端 `just check` 与 `just test`；共享层改动会同时影响 graph 与 plot |

改动按这个顺序做：

1. 确认要展示的信息已经在 Parquet 或 `<stem>_metadata.json` 里；不在就先改 std 的记录侧，plot 只消费记录。
2. 服务端 schema 与 `packages/fly_ruler/plot/src/types/index.ts` 一起改，避免前后端类型漂移；HTTP 边界的 zod 定义同步 `server/schema.ts`。
3. SQL 里的文件路径与列名保持参数化或用引号转义，不接受未校验字符串直接拼进查询。
4. 界面文案同步维护 `src/i18n/messages.ts` 的 `zh-CN` 与 `en-US`。
5. 补一条用例：服务端放 `packages/fly_ruler/plot/tests/server/`，前端放同名目录下的 `*.test.ts`。
6. 共享层改动先跑 graph 的前端测试，再跑 plot 的，两侧都通过才算改完。

## 验证

命令来自 `packages/fly_ruler/plot/justfile`：

| 命令 | 覆盖范围 |
| --- | --- |
| `just setup` | `pnpm install` |
| `just check` | prettier 格式检查（含 `../ui/src`）、eslint（含 `../ui/src`）、`vue-tsc` 类型检查、`deno fmt --check`、`deno lint`、`deno check server/cli.ts` |
| `just test` | Vitest、Deno 服务端回归与隔离 Python 全量导出/搬迁回归 |
| `just build` | 先 `pnpm build` 构建前端 `dist/`，再冻结 staging 并 `deno compile` 生成 `bin/fr-plot` |
| `just test-binary` | 已构建二进制的类型下载、TS 重载、启动脚本、缺少 Deno 时查看与导出 |
| `just pre-commit` | 依次执行 `check test build test-binary` |
| `just dev-server`、`just dev-web` | 后端 Deno 服务与前端 Vite dev server |
| `deno task test` | `tests/server/` 下的服务端用例（app、data、cache、workspace、view、artifact、script） |
| `pnpm test:unit` | 前端 vitest 用例，含 `src/stores/` 与 `src/components/workspace/` |

`deno.jsonc` 的 `lint` task 只覆盖 `server tests/server`，`just check` 调用的就是它；前端 `src/**` 与共享层 `../ui/src` 的格式与静态检查由 prettier、eslint 与 `vue-tsc` 负责，因此不带参数的 `deno lint` 会报出前端既有代码的问题，不属于本组件的检查范围。

手工验证用一份真实记录启动 `fr-plot serve --data-dir <目录> --artifact <产物根>`，确认批次列表、时间范围与曲线和记录里的数值一致，数据源卡片上的关联状态与端口信息跟产物对得上；再改动一个子目录 `.parquet` 或 metadata，确认浏览器自动刷新目录。

## 相关页面

- [plot 组件](../../guide/components/plot.md)：安装、使用范式与排障
- [plot 脚本 API](plot-script-api.md)：脚本入口、视图契约与校验规则
- [graph 实现](graph.md)：std runtime 的 Python 服务与 Vue 前端，可对照其接口划分
- [记录与回读](../../guide/runtime/recording.md)：Parquet 与元数据的产物结构
- [开发者手册](../index.md)：分层与验证入口

## 脚本编辑工作区

`server/script_files.ts` 登记 CLI 入口目录内已有 `.ts/.mts/.tsx` 文件，排除符号链接、隐藏目录和 node_modules；客户端使用登记的相对文件标识，不能提交任意路径。`GET /api/script/files` 返回入口和文件清单，`GET /api/script/file?id=...` 返回内容、SHA-256 修订及只读状态，`PUT /api/script/file` 接收 `{ id, content, revision }`。未知文件返回 404，类型文件或符号链接拒绝写入，修订冲突返回 409；保存使用同目录临时文件替换原文件。

脚本目录监听推送 `scriptChanged` SSE。前端 `scriptStore` 持有多文件草稿、冲突版本、运行日志和面板状态，Monaco 组件负责编辑视图；检查器生命周期不参与脚本执行。`POST /api/script/run` 执行 CLI 关联入口，每次读取最新本地模块，不允许从网页选择其它路径。数据刷新与脚本变化通知保持独立。

Monaco 与 TypeScript worker 经 Vite 打包进 dist，再嵌入独立二进制；按需加载代码编辑模块。文件模型使用一致的虚拟 URI，使相邻相对导入及 plot-api.ts 类型提示可解析。浏览器诊断辅助编辑，服务端 Deno 是执行校验入口。

数据浏览器将 source 与变量搜索分离，以当前 source/batch 为浏览范围，虚拟列表按累计行高计算可见窗口；选中状态以图表及完整曲线标识计算。产物查询仅在两阶段都完成后提交缓存，reset 增加代次阻止旧响应写回；失败保留错误并允许重试。
