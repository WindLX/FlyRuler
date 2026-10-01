# graph 实现：Deno 服务与 Vue 画布

`graph` 是 Deno + TypeScript + Vue 3 应用，发行名 `fr-graph`，`deno compile` 之后是单文件可执行程序：同一个进程里跑 Hono 服务并托管前端 `dist/`，浏览器里的节点图由 Vue Flow 渲染、dagre 布局。这页说明两个目录各自负责什么、对外暴露哪些接口，以及改动时先跑哪些验证。

## 架构原理

```mermaid
flowchart LR
    cli["server/cli.ts<br/>cliffy CLI，默认子命令 serve"]
    app["server/app.ts<br/>Hono 路由、静态托管、错误响应"]
    data["server/data.ts<br/>清单发现、依赖遍历、校验和"]
    dist["dist/<br/>前端构建产物"]
    store["src/stores/systemStore.ts<br/>SystemData → 节点与边"]
    layout["src/composables/useAutoLayout.ts<br/>dagre 横向布局"]
    canvas["src/components/graph/<br/>Vue Flow 画布与交互"]
    cli --> app
    app --> data
    app --> dist
    dist --> store
    store --> layout
    layout --> canvas
```

后端在 `packages/fly_ruler/graph/server/`：

- `cli.ts` 用 `@cliffy/command` 定义 `fr-graph`，把 `serve` 注册为默认子命令，解析 `--artifact`、`--host`、`--port` 后交给 `Deno.serve`，并监听 `SIGINT` 与 `SIGTERM` 做优雅退出；`--artifact` 缺省时取 `resolve(Deno.cwd(), "build", "flyruler")`。
- `app.ts` 的 `createGraphApplication({artifactPath, rootDir, host, port})` 建 Hono 应用，注册 `/api/health` 与 `/api/system`，再挂 `dist/` 静态文件与 SPA 回退；返回值是 `{app, artifactPath, close}`，其中 `artifactPath` 是实际选中的产物路径，用于在启动日志和健康检查里暴露自动选择的结果。
- `data.ts` 的 `createSystemAccess(artifactPath)` 负责产物发现与校验：路径是文件就当清单，是目录时先看 `manifest.json`、再看 `system/manifest.json`，两者都没有就迭代遍历整棵目录树，比较各清单的 mtime，选出最新的 schema-v2 清单；随后沿 `dependencies` 逐级前进，直到遇到 `kind === "system"` 的清单。系统 IR 的位置写成 `system_ir.path`，用 `resolve(dirname(manifestPath), path)` 解析，因此可以指向产物目录之外。

校验有三道：清单本身必须 `schema_version === 2`；进入系统清单时 `kind === "system"`；`system_ir.json` 的原文做 SHA-256，与清单里的 `files.system_ir.checksum` 比对。system IR 的 schema 是 `"fly-ruler.system-ir"`，类型定义集中在 `server/schema.ts` 的 `SystemData`、`BlockData`、`PortDecl`、`PortIr`、`ResourceMeta` 与 `ConnectionData`；`server/data.ts` 与 `src/types/index.ts` 都从它再导出，前后端因此共用同一份定义。

前端在 `packages/fly_ruler/graph/src/`：`stores/systemStore.ts` 把 `SystemData` 摊平成节点与边，节点类型是 `'block' | 'expression' | 'subsystem' | 'exposedInput' | 'exposedOutput'`，`enterSubsystem` 与 `navigateToLevel` 支撑层级导航；`composables/useAutoLayout.ts` 用 `dagre.graphlib.Graph` 以 `rankdir: 'LR'` 计算位置；`components/graph/` 里是 Vue Flow 画布与 Block、Subsystem、ExposedPort、Expression 节点组件；`i18n/messages.ts` 同时维护 `zh-CN` 与 `en-US` 文案。

### 语义边界

- **服务只读产物**：不触发编译，不写入产物目录；产物格式的生成方在 `fly_ruler_core`。
- **浏览器不接收载荷**：只有 `system_ir.json` 进入前端，可执行计划与外部数值载荷不随 `SystemData` 一起下发。
- **schema 校验不依赖第三方校验库**：版本与种类用显式比较，摘要用 `crypto.subtle.digest`；`deno.jsonc` 的 imports 只固定 `hono`、`@std/*`、`@cliffy/command` 与 `npm:dagre`，前端依赖集中在 `package.json`。
- **服务端类型与前端类型同步**：`server/data.ts` 的字段变化要同步 `src/types/index.ts`。
- **端口与连接路径保持 core 的完整路径语义**：路径标签由 `src/utils/path.ts` 派生，展示时不改变真实连接关系。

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

数据契约由三部分决定：清单的 `schema_version` 与 `kind`；`SystemData` 的 `schema`、`name`、`blocks`、`connections`、`system_inputs`、`system_outputs`、`resources`、`subsystems`；每个块的 `config`、`inputs`、`outputs`、`states`、`discrete_states`、`params`、`output_exprs`、`dynamics`、`next_step`、`constraints`、`effects` 与可选 `jacobian`。`subsystems` 递归嵌套，前端据此分层。

## 扩展点

| 改动目标与源码位置 | 首先验证 |
| --- | --- |
| **产物发现、依赖遍历与校验**：`packages/fly_ruler/graph/server/data.ts` | `deno test --allow-read --allow-write --allow-env tests/server/data_test.ts` |
| **HTTP 路由、静态托管与错误响应**：`packages/fly_ruler/graph/server/app.ts` | `deno test --allow-read --allow-write --allow-env tests/server/app_test.ts` |
| **CLI 子命令、选项与默认值**：`packages/fly_ruler/graph/server/cli.ts` | `deno check server/cli.ts` 与 `deno task test` |
| **节点与边的构建、层级导航**：`packages/fly_ruler/graph/src/stores/systemStore.ts` | `deno test --allow-read --allow-write --allow-env tests/frontend/system_store_test.ts` |
| **自动布局**：`packages/fly_ruler/graph/src/composables/useAutoLayout.ts` | `deno test --allow-read --allow-write --allow-env tests/frontend/auto_layout_test.ts` |
| **路径标签与端口引用**：`packages/fly_ruler/graph/src/utils/path.ts` | `deno test --allow-read --allow-write --allow-env tests/frontend/path_test.ts` |
| **画布与交互组件**：`packages/fly_ruler/graph/src/components/graph/` | `pnpm exec vue-tsc -b` 与浏览器里的手工检查 |
| **面板状态持久化**：`packages/fly_ruler/graph/src/stores/uiStore.ts` | `deno test --allow-read --allow-write --allow-env tests/frontend/ui_store_test.ts` |
| **两种语言的界面文案**：`packages/fly_ruler/graph/src/i18n/messages.ts` | `pnpm exec vue-tsc -b` 与两种语言的界面检查 |
| **产物格式或 schema 版本**：属于 `fly_ruler_core` 的实现变更，先在那里落地，再同步 `packages/fly_ruler/graph/server/data.ts` 与 `src/types/index.ts` | core 侧回归与 `deno task test` |

## 验证

命令来自 `packages/fly_ruler/graph/justfile`；在该目录下执行：

| 命令 | 覆盖范围 |
| --- | --- |
| `just check` | 依次执行 `pnpm format:check`、`pnpm lint`、`pnpm exec vue-tsc -b`、`deno fmt --check server tests`、`deno task lint`、`deno check server/cli.ts` |
| `just test` | `deno task test`，即 `deno test --allow-read --allow-write --allow-env tests/` |
| `just fmt` | `pnpm format` 与 `deno fmt server tests` |
| `just build` | `pnpm build` 与 `deno task compile` |
| `just pre-commit` | 依次执行 `check`、`test`、`build` |
| `just dev-server` | 开发模式的 Deno API，`packages/fly_ruler/graph/justfile` 把参数转给 `deno task dev`，例如 `deno task dev serve --artifact test_data/artifact` |
| `just dev-web` | 开发模式的 Vite 前端，`/api` 代理到后端 |

`deno.jsonc` 的 tasks 提供 `dev`、`test`、`lint`、`compile`、`compile:linux`、`compile:windows`、`build`、`preview`、`clean`；`just check` 通过 `deno task lint` 调服务端 lint，`deno fmt --check` 与 `deno check` 仍由 `just check` 直接调用。

回归共 6 个文件 19 例：`tests/server/data_test.ts` 覆盖直接清单、经 plan、backend、native、project 清单找到系统产物、构建目录下按 mtime 选最新产物，以及显式指向旧 schema 时的报错；`tests/server/app_test.ts` 覆盖 `/api/health` 与 `/api/system`；`tests/frontend/system_store_test.ts` 覆盖 SO3 存储表示、Jacobian 节点与依赖、Effect 节点与 Expr 节点的区分、面包屑取叶子名；`tests/frontend/auto_layout_test.ts`、`tests/frontend/path_test.ts`、`tests/frontend/ui_store_test.ts` 覆盖布局、路径标签与面板状态。新增接口时同步前端的调用点与 `packages/fly_ruler/graph/README.md`。

## 相关页面

- [graph 组件](../../guide/components/graph.md)：用途、安装、使用范式与排障
- [API 参考](../../api/index.md)：覆盖八个 Python 包（`fly_ruler_core`、`fly_ruler_std`、四个模型包与两个桥接包）的公开签名；graph 是 Deno 程序，接口以上面的 CLI 与 HTTP 表为准
- [开发者手册](../index.md)：分层与验证入口
