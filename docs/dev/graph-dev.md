# Graph 开发

`fly_ruler_graph` 的架构概览与扩展指南。

## 技术栈

| 层   | 技术                          | 说明                             |
| ---- | ----------------------------- | -------------------------------- |
| 后端 | Deno + Hono + TypeScript      | HTTP API + 静态文件服务 + SPA fallback |
| CLI  | Cliffy                        | 命令行框架，支持子命令与类型安全 |
| 前端 | Vue 3 + Pinia + Vue Flow      | 交互式节点图浏览器               |
| 布局 | dagre                         | 中间语义节点布局，根输入/输出固定两侧 |
| 样式 | Tailwind CSS 4                | 暗色 / 亮色主题                  |
| 图标 | lucide-vue-next               | SVG 图标库                       |
| 打包 | `deno compile --self-extracting` | 单文件 CLI 可执行程序         |

## 目录结构

```
toolkit/fly_ruler_graph/
├── server/            # Deno + Hono 后端
│   ├── cli.ts         # CLI 入口（Cliffy 命令、信号处理）
│   ├── app.ts         # Hono HTTP 应用（路由、静态文件、SPA fallback）
│   └── data.ts        # JSON 文件读取与解析
├── tests/server/      # 服务端测试
│   └── data_test.ts   # data.ts 单元测试
├── scripts/           # 安装与工具脚本
│   └── install.sh     # 一键安装 / 卸载脚本
├── src/               # Vue 前端
│   ├── api/           # HTTP 请求封装（client.ts）
│   ├── components/    # UI 组件
│   │   ├── base/      # 通用组件（BaseButton, BaseSelect, BaseToastRegion）
│   │   ├── graph/     # 画布节点（BlockNode, SubsystemNode, ExposedPortNode, FlowCanvas）
│   │   ├── layout/    # 布局组件（AppShell, AppTopBar）
│   │   └── panels/    # 侧边栏面板（SystemOverviewPanel, InspectorPanel, BreadcrumbNav）
│   ├── composables/   # 复合 API hooks（useAutoLayout）
│   ├── stores/        # Pinia 状态管理（systemStore, uiStore）
│   ├── types/         # TypeScript 类型定义
│   ├── i18n/          # 国际化（vue-i18n, zh-CN + en-US）
│   └── utils/         # 工具函数
├── test_data/         # 测试用 System JSON 文件
├── bin/               # CLI 编译产物（git ignored）
├── dist/              # Vite 构建产物（git ignored）
├── deno.jsonc         # Deno 配置（imports、tasks、lint）
├── package.json       # Node 前端依赖（pnpm）
└── vite.config.ts     # Vite 配置（含 /api 代理）
```

## 数据流

```
Python System 对象
  │  dump_system_to_file(payloads="external")
  ▼
磁盘 JSON 文件
  │  Deno.readTextFile() + JSON.parse()
  ▼
server/data.ts (SystemData)
  │  GET /api/system
  ▼
api/client.ts (fetch)
  │
  ▼
Pinia systemStore (ref<SystemData>)
  │  computed: currentNodes / currentEdges
  ▼
Vue Flow 画布 + 侧边栏面板
```

## 核心组件

### SystemStore（`src/stores/systemStore.ts`）

管理系统数据的加载、缓存和当前视图状态：

- `loadSystem()` — 从 API 获取 `SystemData` 并存入 Pinia ref
- `pathStack` — 层级导航栈（当前版本中 `currentSystem` 始终为根系统）
- `currentSystem` — 根据当前路径栈计算当前作用域的系统数据
- `currentNodes` / `currentEdges` — 将当前系统数据转换为 Vue Flow 格式
- `showExpressionNodes` — 控制 synthetic expression block 是 mini 节点还是完整 Block
- `selectedNodeId` — 当前选中节点 ID
- `selectedBlock` / `selectedSubsystem` / `selectedExposedInput` / `selectedExposedOutput` — 基于选中 ID 的计算属性

### UIStore（`src/stores/uiStore.ts`）

管理全局 UI 状态：

- `theme` — 暗色 / 亮色主题，持久化到 localStorage
- `leftPanelOpen` / `rightPanelOpen` — 左右侧边栏开合状态
- `toasts` — 全局提示消息队列
- `dialog` — 全局对话框管理

### 面板组件

- **SystemOverviewPanel** — 左侧概览栏，展示系统名、统计、暴露端口、接口别名、子系统列表、Block 列表、连接数
- **InspectorPanel** — 右侧检查器，根据选中节点类型展示详细信息：
  - Block：name、type_id、config、ports（inputs/outputs/states/discrete_states/params）
  - Subsystem：内部统计、暴露端口、接口别名、连接详情
  - 暴露端口：信号元数据 + target_port_path
- **BreadcrumbNav** — 顶部面包屑导航，显示当前层级路径

### 画布节点

- **BlockNode** — 带输入/输出/状态/参数句柄的 Vue Flow 节点
- **SubsystemNode** — 子系统节点，可双击进入
- **ExposedPortNode** — 暴露端口节点（IN / OUT）
- **ExpressionNode** — 紧凑表达式节点，保留连接细节但降低拓扑噪声
- **FlowCanvas** — 画布容器，含分层自动布局、表达式节点开关和稳定 fitView

### 布局策略

- 系统输入固定在最左侧紧凑列，系统输出固定在最右侧紧凑列。
- Block、Subsystem 和表达式节点作为中间语义节点参与 dagre。
- 默认将 `_expr_` synthetic block 渲染为 mini 节点；调试时可展开为完整 Block。
- 子系统和面包屑导航完成布局后再执行 `fitView`，避免聚焦到旧节点或局部节点。

## 后端 API

| 路由          | 方法 | 说明                     |
| ------------- | ---- | ------------------------ |
| `/api/health` | GET  | 健康检查 + 当前文件路径  |
| `/api/system` | GET  | 返回完整 SystemData JSON |

## 扩展点

- **添加新的节点类型**：在 `components/graph/` 中新建 Vue 组件，在 `systemStore` 的 `currentNodes` 计算属性中生成对应节点数据
- **新增 API 端点**：在 `server/app.ts` 注册路由，在 `src/api/client.ts` 添加前端调用
- **扩展检查器**：在 `InspectorPanel.vue` 中新增 `<template v-else-if="...">` 分支处理新的选中类型
- **国际化**：在 `src/i18n/messages.ts` 中添加新的翻译键，中英文均需覆盖

## 开发命令

```bash
cd toolkit/fly_ruler_graph
pnpm install

# 前端开发（HMR，自动代理 /api → Deno 后端）
pnpm dev

# 启动 Deno 后端（端口 18001）
deno task dev serve --file test_data/test_system.json

# 运行服务端测试
deno task test

# 前端类型检查
pnpm vue-tsc --noEmit

# 构建前端
pnpm build

# 编译 CLI 单文件
deno task compile        # Linux → bin/fr-graph

# 安装到系统 PATH
bash scripts/install.sh
```

## 相关页面

- [Graph 工具 (用户手册)](/guide/graph)
- [系统搭建](/guide/system-building)
- [Plot 开发](/dev/plot-dev)
