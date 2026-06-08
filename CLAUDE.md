# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## 项目定位

`fly_ruler_graph` 是 FlyRuler 的可视化系统图编辑器，读取 `fly_ruler_core` 序列化生成的 System JSON，以交互式节点图展示模型拓扑结构。采用 Deno 单一进程同时服务 Hono API 和 Vue 前端静态文件。

## 技术栈

| 层 | 技术 |
|---|---|
| 运行时 | Deno（后端 + 编译为单文件 CLI） |
| 后端框架 | Hono |
| CLI | Cliffy (`@cliffy/command`) |
| 前端框架 | Vue 3 Composition API + `<script setup>` + TypeScript |
| 状态管理 | Pinia |
| 图引擎 | Vue Flow + dagre（自动布局） |
| 样式 | Tailwind CSS 4 + CSS 变量主题 |
| 构建 | Vite |
| i18n | vue-i18n（默认 `zh-CN`，备选 `en-US`） |

## 常用命令

```bash
# ── 开发 ──
# 终端1：Deno API 后端
pnpm dev                    # 等价于 deno task dev serve --file test_data/test_system.json
# 或完整命令：
deno task dev serve --file test_data/test_system.json

# 终端2：Vite 前端（自动代理 /api → 127.0.0.1:18001）
pnpm dev                    # 端口 5173

# ── 构建 ──
pnpm build                  # Vue 前端 → dist/
deno task compile           # deno compile → bin/fr-graph（Linux）
deno task compile:windows   # 编译 Windows 可执行文件

# ── 安装 ──
bash scripts/install.sh     # 安装 fr-graph 到 ~/.local/bin 或 /usr/local/bin
bash scripts/install.sh --uninstall

# ── 测试 ──
deno test                   # 运行所有服务端测试
deno test --allow-read --allow-write --allow-env tests/server/app_test.ts   # 单文件
deno test --allow-read --allow-write --allow-env -n "GET /api/system"       # 单个用例

# ── 代码质量 ──
pnpm lint                   # ESLint
pnpm lint:fix               # ESLint 自动修复
pnpm format                 # Prettier 格式化
pnpm format:check           # Prettier 检查
```

## 数据流

```
fly_ruler_core.serializers.dump_system_to_file() → system.json
                          │
                          ▼
              server/data.ts  createSystemAccess(filePath)
                          │  解析 JSON → SystemData
                          ▼
              server/app.ts  Hono: /api/system, /api/health
                          │
                          ▼
              src/api/client.ts  fetch(/api/system)
                          │
                          ▼
              src/stores/systemStore.ts
                  currentNodes (GraphNode[]) + currentEdges (GraphEdge[])
                          │
                          ▼
              src/composables/useAutoLayout.ts  dagre LR 布局 + 端口重排序
                          │
                          ▼
              FlowCanvas.vue  VueFlow 渲染
```

## 架构要点

### 后端（server/）

- **`cli.ts`**：Cliffy CLI 入口。默认子命令 `serve`，`--file` 必填，`--host/--port` 可选（默认 127.0.0.1:18001）。
- **`app.ts`**：Hono 应用。API 路由 `/api/health`、`/api/system`；其余路径从 `dist/` 提供静态文件；SPA fallback 到 `index.html`。
- **`data.ts`**：System JSON 解析。`SystemData` schema 为 `fly-ruler.system-ir`。`blocks` 为 `Record<string, BlockData>`（完整路径为 key）。

### 前端（src/）

- **Store**：
  - `systemStore`：管理 system 数据、节点/边计算属性、选中状态。`currentSystem` 始终为根系统（无嵌套子系统层级，subsystem 相关 API 保留但返回空）。
  - `uiStore`：主题（light/dark，存 localStorage）、面板开关、toast、dialog。
- **API 客户端**：`src/api/client.ts` 通过 `fetch(/api/...)` 访问后端，vite.config.ts 中配置 `/api` 代理到 `127.0.0.1:18001`。
- **布局**：`src/composables/useAutoLayout.ts` 使用 dagre（`rankdir: "LR"`）自动计算节点位置，布局后对每节点重排序端口（connected 端口按目标 Y 坐标排序，减少边交叉）。节点宽度固定 `NODE_WIDTH = 200`，高度按端口数动态计算。
- **节点渲染**：
  - `BlockNode`：显示 type_id（标签）、名称、input/output（带 handle）、state/discrete_state/param（仅展示）。
  - `ExposedPortNode`：圆形节点，system_inputs（绿色 source handle 在右）、system_outputs（蓝色 target handle 在左）。
  - `SubsystemNode`：保留但当前无层级导航功能。

### 连接与端口约定

- 连接路径格式：`owner::port_name`。`owner` 为 `Root` 表示系统级端口；`owner` 为 `Root.blockName` 表示 Block 端口。
- `splitPortRef()` 按最后一个 `::` 分割路径。
- 暴露端口节点 ID 前缀：`__in_`（system_input）、`__out_`（system_output）。
- Handle ID 等于端口名。Edge 的 `sourceHandle`/`targetHandle` 也是端口名。
- 所有连接都在 `connections` 字段中。

### 主题系统

CSS 变量定义在 `src/style.css` 的 `:root` / `[data-theme="dark"]` 中。切换时通过 `document.documentElement.dataset.theme` 和 `document.body.dataset.theme` 更新。Vue Flow 的自定义样式也定义在此文件中。

### i18n

消息定义在 `src/i18n/messages.ts`。默认 locale 为 `zh-CN`，存 `localStorage.fr-graph-locale`。新增文案需同时提供 `zh-CN` 和 `en-US`。

## 测试

服务端测试在 `tests/server/` 中，使用 Deno 内置测试框架（`@std/assert`）。测试通过 `createGraphApplication({ port: 0 })` 创建应用实例，直接用 `app.fetch()` 发起请求（无需启动真实服务器）。测试数据使用 `test_data/test_system.json`。

## 二进制分发

`deno compile --include dist/ --self-extracting` 将 `dist/` 嵌入二进制，运行时自解压到临时目录。因此生产构建必须 **先 `pnpm build` 再 `deno task compile`**。

## 开发注意事项

- 修改前端后需重新 `pnpm build` 才能在编译后的 `fr-graph` 二进制中看到效果。
- `deno task dev` 前端热重载仅通过 Vite 代理生效；直接访问 Deno 端口看到的是上一次构建的 `dist/` 内容。
- 后端类型（`server/data.ts`）和前端类型（`src/types/index.ts`）目前分别维护，需保持同步。
- 系统 JSON schema 为 `fly-ruler.system-ir`，由 `fly_ruler_core` 生成，不在本仓库定义。
