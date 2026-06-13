# Plot 开发

`fly_ruler_plot` 的架构概览与扩展指南。

## 技术栈

| 层   | 技术                              | 说明                         |
| ---- | --------------------------------- | ---------------------------- |
| 后端 | Deno + Hono + TypeScript + DuckDB | HTTP API + 原生 Parquet 查询 |
| CLI  | Cliffy                          | 命令行框架，支持子命令与类型安全 |
| 前端 | Vue 3 + Pinia + ECharts           | 交互式图表                   |
| 构建 | Vite + Tailwind CSS               | 前端开发/生产构建            |
| 打包 | `deno compile`                    | 单文件 CLI 可执行程序        |

## 目录结构

```
toolkit/fly_ruler_plot/
├── server/            # Deno + Hono 后端
│   ├── cli.ts         # CLI 入口（Cliffy 命令、信号处理）
│   ├── app.ts         # Hono HTTP 应用（路由、静态文件、SPA fallback）
│   ├── data.ts        # DuckDB 查询引擎
│   ├── workspace.ts   # 工作区持久化
│   └── cache.ts       # 缓存目录管理（XDG 标准路径）
├── tests/             # 服务端测试
│   └── server/        # cache、workspace、app 的单元测试
├── scripts/           # 安装与工具脚本
│   └── install.sh     # 一键安装/卸载脚本
├── src/               # Vue 前端
│   ├── App.vue
│   ├── main.ts
│   ├── api/           # HTTP 请求封装
│   ├── components/    # UI 组件
│   ├── composables/   # 复合 API hooks
│   ├── stores/        # Pinia 状态管理
│   ├── types/         # TypeScript 类型
│   └── utils/         # 工具函数
├── bin/               # CLI 编译产物
├── deno.jsonc         # Deno 配置（imports、tasks）
└── vite.config.ts     # Vite 配置（含 proxy）
```

## 数据流

```
CLI (--data-dir) → DuckDB 扫描 .parquet 文件
     → Hono API (/api/catalog, /api/catalog/:sourceId, /api/data, /api/events)
     → Vue 前端 (api/client.ts)
     → Pinia Store → ECharts
```

## 后端 API

| 路由                       | 方法   | 说明                       |
| -------------------------- | ------ | -------------------------- |
| `/api/health`              | GET    | 健康检查                   |
| `/api/catalog`             | GET    | 列出所有数据集             |
| `/api/catalog/:id`         | GET    | 单个数据集详情             |
| `/api/structure/:filename` | GET    | 变量树、批次、时间范围     |
| `/api/files`               | GET    | 列出所有数据文件（与 catalog 重复） |
| `/api/events`              | GET    | SSE 实时推送：Parquet 文件变化时广播 `catalogChanged` 事件 |
| `/api/series/query`        | POST   | 按条件查询时间序列         |
| `/api/data`                | POST   | 按列/批次/时间范围读取数据 |
| `/api/workspace`           | GET    | 读取工作区快照             |
| `/api/workspace`           | PUT    | 保存工作区快照             |
| `/api/cache`               | DELETE | 清理所有缓存数据           |

详见 [Plot HTTP API](/api/plot-api)。

## 工作区持久化

用户布局和曲线设置保存在平台缓存目录中：

- Linux: `~/.cache/fr-plot/workspaces/{datadir_sha1}.json`
- macOS: `~/Library/Caches/fr-plot/workspaces/{datadir_sha1}.json`
- Windows: `%LOCALAPPDATA%/fr-plot/Cache/workspaces/{datadir_sha1}.json`

首次访问时自动从旧的 `.runtime/workspaces/` 路径迁移。

## 扩展点

- **添加新图表类型**：在 `components/` 中新建组件，注册到 `App.vue` 的布局管理器
- **新增 API 端点**：在 `server/app.ts` 注册路由，在 `src/api/` 添加前端调用
- **支持更多数据格式**：扩展 `server/data.ts` 的 DuckDB 查询逻辑

## 开发命令

```bash
cd toolkit/fly_ruler_plot
pnpm install

# 前端开发（HMR，自动代理 /api → Deno 后端）
pnpm dev

# 启动 Deno 后端（端口 18000）
deno task dev -- --data-dir ../../packages/fly_ruler_std/results_batch

# 运行服务端测试
deno task test

# 构建前端
pnpm build

# 编译 CLI 单文件
deno task compile        # Linux → bin/fr-plot
deno task compile:windows # Windows → bin/fr-plot.exe

# 安装到系统 PATH
bash scripts/install.sh
```

## 相关页面

- [Plot 工具 (用户手册)](/guide/plot)
- [Plot HTTP API](/api/plot-api)
