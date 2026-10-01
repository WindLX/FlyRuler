# plot 实现：Deno 服务与 ECharts 前端

`fr-plot` 是一个 Deno 单进程应用：同一个进程注册 HTTP 与 SSE 接口、托管已经构建好的前端 `dist/`，并在编译后打包成单文件可执行程序。这页说明服务端各文件的分工、对外暴露的 CLI 与 HTTP 接口，以及改动某一处时要动哪些文件、跑哪些验证。使用方式见[plot 组件](../../guide/components/plot.md)。

## 架构原理

代码集中在 `packages/fly_ruler/plot/`，服务端在 `server/`，前端在 `src/`：

```text
packages/fly_ruler/plot/
├── server/
│   ├── cli.ts        Cliffy CLI：默认子命令 serve，另有 cache clear
│   ├── app.ts        Hono 应用：API 路由、SSE、静态资源与 SPA 回退
│   ├── data.ts       DuckDB 查询：数据集列表、结构、曲线数据、变量树
│   ├── workspace.ts  工作区快照的读写与旧布局迁移（zod 校验）
│   └── cache.ts      平台缓存目录与清理
├── src/              Vue 3 + Pinia + ECharts 前端
│   ├── api/client.ts 调 /api/* 的封装
│   ├── stores/       catalog、chart、series、ui 四个 store
│   └── composables/  useCatalogSync 等目录同步与图表组合逻辑
└── tests/server/     Deno 服务端用例
```

`server/cli.ts` 解析参数并启动 `Deno.serve`，把 `createPlotApplication({ dataDir, rootDir, host, port, dev })` 返回的应用交给运行时；目录监听也在这一层，用 `Deno.watchFs(dataDir, { recursive: false })` 盯顶层变化。`server/app.ts` 建 Hono 实例，挂 API 路由、SSE 与静态文件中间件，`broadcast` 只向已连接的 SSE 客户端推事件。`server/data.ts` 用 `@duckdb/node-api` 在 Parquet 上直接查询，不把整份数据读进内存，并按列名构建变量树。`server/workspace.ts` 把快照写到 `server/cache.ts` 给出的缓存目录。

`deno.jsonc` 固定了 `hono`、`zod`、`@duckdb/node-api`、`@std/*` 与 `@cliffy/command` 的来源，任务用 `deno task` 调用；前端依赖与脚本在 `package.json`，构建走 Vite。

### 语义边界

- **数据目录只取顶层**：`listFiles` 只读 `dataDir` 直接子项里的 `.parquet`，目录监听也用 `recursive: false`；子目录不参与发现，也不触发刷新。
- **列名即语义**：变量树由 `buildVariableTree` 按 `category:path` 与 `category:path[index]` 解析列名，没有 `:` 的列与 `batch`、`step`、`time` 三个系统列被跳过。plot 不依赖 std 的 `Loader` 还原路径，只要求列名符合记录侧的命名规则。
- **元数据可选**：同目录的 `<stem>_metadata.json` 存在就随数据集一起返回，缺失不影响列结构与出图。
- **只读数据**：服务不改写 Parquet 与元数据，写入只发生在平台缓存目录的 `workspaces/` 下。
- **工作区按数据目录隔离**：`workspaceId` 取数据目录绝对路径的 SHA-1 前 12 位，同一台机器上不同数据目录各有自己的快照。
- **降采样在服务端完成**：`queryData` 按 `max_points` 用 `row_number()` 抽稀，返回的 `points` 与 `stats` 都是抽稀后的结果。

## 公开接口

### 命令行

| 命令或选项 | 默认值 | 说明 |
| --- | --- | --- |
| `fr-plot` | 子命令 `serve` | 不带子命令时等价于 `fr-plot serve` |
| `--data-dir` | 无默认值；依次取 `--data-dir`、环境变量 `DATA_DIR`、字面量 `results` | 数据目录，相对当前工作目录解析 |
| `--host` | `127.0.0.1` | 监听地址 |
| `--port` | `18000` | 监听端口 |
| `--dev` | `false` | 开发模式：静态资源加 `Cache-Control: no-store`，HTTP 错误响应附带 `stack`（生产模式只回 `detail`）；不改变前端资源来源，热更新由 Vite dev server 提供 |
| `fr-plot cache clear` |  | 清空缓存目录并打印 `Cache cleared: <path> (<removed> items)` |
| `fr-plot --version`、`fr-plot --help` |  | Cliffy 内置，版本号来自 `packages/fly_ruler/plot/version.json` |

前端开发需要两个进程：`just dev-server` 起 Deno 服务（默认 `18000`），`just dev-web` 起 Vite dev server（默认 `http://localhost:5173`）；`packages/fly_ruler/plot/vite.config.ts` 把 `/api` 代理到 `http://127.0.0.1:18000`。

### HTTP 端点

| 方法与路径 | 说明 |
| --- | --- |
| `GET /api/health` | 返回 `status` 与当前挂载的 `data_dir` |
| `GET /api/catalog` | 列出顶层 `.parquet`，每项含 `id`、`name`、`size` 与可选 `metadata` |
| `GET /api/catalog/:sourceId` | 返回单个数据集的 `batches`、`time_range`、`variables` 与全部 `columns` |
| `POST /api/series/query` | 按 `selections`（`sourceId`、`batch`、`column`）、`timeRange`、`maxPoints` 返回曲线点与统计 |
| `GET /api/workspace` | 读取当前数据目录的工作区快照，不存在时返回 `null` |
| `PUT /api/workspace` | 保存工作区快照，经 zod 校验后写入缓存目录 |
| `DELETE /api/cache` | 清空缓存目录，返回 `status`、`message`、`path`、`removed` |
| `GET /api/events` | SSE；连接先收到 `connected`，顶层 `.parquet` 变化时推 `catalogChanged` |
| `GET /api/files` | 旧端点，与 `GET /api/catalog` 返回同一份数据，保留兼容 |
| `GET /api/structure/:filename` | 旧端点，与 `GET /api/catalog/:sourceId` 同源，保留兼容 |
| `POST /api/data` | 旧端点，按 `filename`、`batch_idx`、`columns`、`t_start`、`t_end`、`max_points` 查询并抽稀 |

`POST /api/series/query` 的 `maxPoints` 省略时，服务端按 `max_points` 默认值抽稀；`GET`/`PUT /api/workspace` 的工作区快照 schema 也用同一个默认值。两处取值都来自 `packages/fly_ruler/plot/src/types/index.ts` 的 `DEFAULT_MAX_POINTS`（1600），排查点数差异时先确认调用方是否显式传值。

> [!NOTE]
>
> 这里的 CLI 与 HTTP schema 就是 plot 的公开签名，事实源是 `packages/fly_ruler/plot/server/cli.ts` 与 `packages/fly_ruler/plot/server/app.ts`。
>
> `docs/api/` 由 Python docstring 生成，只收录 `fly_ruler_core`、`fly_ruler_std` 等 Python 包；plot 是 Deno 应用，不进入该参考。

改动端点时同步 `packages/fly_ruler/plot/src/types/index.ts`，它同时被前端 store 与服务端校验后的返回值使用。

## 扩展点

路径相对仓库根：

| 改动目标与源码位置 | 首先验证 |
| --- | --- |
| **新增或修改 HTTP 端点**：`packages/fly_ruler/plot/server/app.ts`、`packages/fly_ruler/plot/server/data.ts` | `deno task test` 里的 `tests/server/app_test.ts` |
| **变量树与列名解析**：`packages/fly_ruler/plot/server/data.ts` 的 `buildVariableTree` | `tests/server/app_test.ts` 对 `effect` 类别与结构返回的用例 |
| **CLI 选项与子命令**：`packages/fly_ruler/plot/server/cli.ts` | `deno check server/cli.ts`（在 `packages/fly_ruler/plot` 下运行，属于 `just check` 的一步） |
| **缓存目录与清理**：`packages/fly_ruler/plot/server/cache.ts` | `tests/server/cache_test.ts` |
| **工作区快照 schema 与旧布局迁移**：`packages/fly_ruler/plot/server/workspace.ts`、`packages/fly_ruler/plot/src/types/index.ts` | `tests/server/workspace_test.ts` |
| **目录监听与 SSE 广播**：`packages/fly_ruler/plot/server/cli.ts` 的 `Deno.watchFs`、`packages/fly_ruler/plot/server/app.ts` 的 `broadcast` | 启动服务后改动顶层 `.parquet`，观察 `GET /api/events` 是否收到 `catalogChanged` |
| **图表渲染与交互**：`packages/fly_ruler/plot/src/components/workspace/`、`packages/fly_ruler/plot/src/composables/` | `pnpm test:unit`，用例在 `src/components/workspace/WorkspaceLayout.test.ts` |
| **前端状态与查询编排**：`packages/fly_ruler/plot/src/stores/`、`packages/fly_ruler/plot/src/api/client.ts` | `pnpm test:unit` 与手工加载一个数据集 |

改动按这个顺序做：

1. 确认要展示的信息已经在 Parquet 或 `<stem>_metadata.json` 里；不在就先改 std 的记录侧，plot 只消费记录。
2. 服务端 schema 与 `packages/fly_ruler/plot/src/types/index.ts` 一起改，避免前后端类型漂移。
3. SQL 里的文件路径与列名保持参数化或用引号转义，不接受未校验字符串直接拼进查询。
4. 界面文案同步维护 `src/i18n/messages.ts` 的 `zh-CN` 与 `en-US`。
5. 补一条用例：服务端放 `packages/fly_ruler/plot/tests/server/`，前端放同名目录下的 `*.test.ts`。

## 验证

命令来自 `packages/fly_ruler/plot/justfile`：

| 命令 | 覆盖范围 |
| --- | --- |
| `just setup` | `pnpm install` |
| `just check` | prettier 格式检查、eslint、`vue-tsc` 类型检查、`deno fmt --check`、`deno lint`、`deno check server/cli.ts` |
| `just test` | 先 `pnpm test:unit` 跑 vitest，再 `deno task test` 跑服务端用例 |
| `just build` | 先 `pnpm build` 构建前端 `dist/`，再 `deno task compile` 生成 `bin/fr-plot` |
| `just pre-commit` | 依次执行 `check test build` |
| `just dev-server`、`just dev-web` | 后端 Deno 服务与前端 Vite dev server |
| `deno task test` | `tests/server/` 下的服务端用例（app、cache、workspace） |
| `pnpm test:unit` | 前端 vitest 用例，位于 `src/components/workspace/WorkspaceLayout.test.ts` |

`deno.jsonc` 的 `lint` task 只覆盖 `server tests/server`，`just check` 调用的就是它；前端 `src/**` 的格式与静态检查由 prettier、eslint 与 `vue-tsc` 负责，因此不带参数的 `deno lint` 会报出前端既有代码的问题，不属于本组件的检查范围。

手工验证用一份真实记录启动 `fr-plot serve --data-dir <目录>`，确认批次列表、时间范围与曲线和记录里的数值一致；再改动一个顶层 `.parquet`，确认浏览器自动刷新目录。

## 相关页面

- [plot 组件](../../guide/components/plot.md)：安装、使用范式与排障
- [graph 实现](graph.md)：同为 Deno 服务加 Vue 前端的工具，可对照其接口划分
- [记录与回读](../../guide/runtime/recording.md)：Parquet 与元数据的产物结构
- [开发者手册](../index.md)：分层与验证入口
