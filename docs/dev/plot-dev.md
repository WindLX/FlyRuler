# Plot 开发

`fly_ruler_plot` 的架构概览与扩展指南。

## 技术栈

| 层   | 技术                              | 说明                         |
| ---- | --------------------------------- | ---------------------------- |
| 后端 | Deno + Hono + TypeScript + DuckDB | HTTP API + 原生 Parquet 查询 |
| 前端 | Vue 3 + Pinia + ECharts           | 交互式图表                   |
| 构建 | Vite + Tailwind CSS               | 前端开发/生产构建            |
| 打包 | `deno compile`                    | 单文件 CLI 可执行程序        |

## 目录结构

```
toolkit/fly_ruler_plot/
├── server/            # Deno + Hono 后端
│   ├── cli.ts         # CLI 入口（参数解析、信号处理）
│   ├── app.ts         # Hono HTTP 应用（路由、静态文件、SPA fallback）
│   ├── data.ts        # DuckDB 查询引擎
│   └── workspace.ts   # 工作区持久化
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
     → Hono API (/api/catalog, /api/structure/:file, /api/data)
     → Vue 前端 (api/catalog.ts, api/data.ts)
     → Pinia Store → ECharts
```

## 后端 API

| 路由                       | 方法 | 说明                       |
| -------------------------- | ---- | -------------------------- |
| `/api/health`              | GET  | 健康检查                   |
| `/api/catalog`             | GET  | 列出所有数据集             |
| `/api/catalog/:id`         | GET  | 单个数据集详情             |
| `/api/structure/:filename` | GET  | 变量树、批次、时间范围     |
| `/api/series/query`        | POST | 按条件查询时间序列         |
| `/api/data`                | POST | 按列/批次/时间范围读取数据 |

详见 [Plot HTTP API](/api/plot-api)。

## 工作区持久化

用户布局和曲线设置保存在：

```
.runtime/workspaces/{datadir_sha1}.json
```

工作区快照结构（Zod schema）：

```typescript
// 包含 charts[], curves[], timeRange, 等
```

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

# 启动 Deno 后端（端口 5174）
pnpm backend -- --data-dir ../../packages/fly_ruler_std/results_batch
# 或：deno task dev -- --data-dir ../../packages/fly_ruler_std/results_batch

# 构建前端
pnpm build

# 编译 CLI 单文件
pnpm preview          # 编译 Linux 并运行
# 或：deno task compile:linux / compile:windows
```

## 相关页面

- [Plot 工具 (用户手册)](/guide/plot)
- [Plot HTTP API](/api/plot-api)
