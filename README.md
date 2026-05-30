# FlyRuler Graph

`fly_ruler_graph` 是 FlyRuler 的可视化系统图编辑器，用于浏览和检查模型拓扑结构。它通过一个 Deno 进程同时提供 Web 界面与数据 API，读取系统 JSON 描述文件并以交互式节点图展示。
支持编译为单文件 CLI 可执行程序，无需依赖即可运行。

## 快速安装

```bash
# 1. 编译二进制
pnpm build               # 构建前端 dist/
deno task compile        # 编译 → bin/fr-graph

# 2. 安装到系统 PATH
bash scripts/install.sh

# 3. 卸载
bash scripts/install.sh --uninstall
```

安装后可直接使用：

```bash
fr-graph serve --data-dir /path/to/systems
fr-graph cache clear
```

## 功能概览

- 读取系统 JSON 描述文件，自动生成交互式节点图
- 支持 Block、Subsystem、Exposed Port 节点类型
- 双击子系统节点进入层级导航
- 自动布局未定位节点（基于拓扑排序的分层布局）
- 实时监视数据目录，文件变更自动刷新
- 单文件 CLI 部署（无需 Node/Deno 运行时）

## 使用

### 快速启动（编译后的 CLI）

```bash
cd toolkit/fly_ruler_graph
pnpm build               # 构建前端
deno task compile        # 编译为单文件
./bin/fr-graph serve --data-dir test_data
```

### 开发模式（前端 HMR + 后端 API）

需要同时启动前端和后端：

```bash
# 终端1：启动 Deno API 后端
deno task dev -- --data-dir test_data

# 终端2：启动 Vite 前端（自动代理 /api → 后端）
pnpm dev
```

浏览器打开 `http://localhost:5173`。

### CLI 命令

| 命令                    | 说明                 |
| ----------------------- | -------------------- |
| `fr-graph serve`        | 启动服务（默认命令） |
| `fr-graph cache clear`  | 清理缓存目录         |
| `fr-graph --version`    | 显示版本号           |
| `fr-graph --help`       | 显示帮助信息         |

### serve 参数

| 参数         | 默认值                              | 说明           |
| ------------ | ----------------------------------- | -------------- |
| `--data-dir` | `systems`（或 `DATA_DIR` 环境变量） | 系统 JSON 目录 |
| `--host`     | `127.0.0.1`                         | 监听地址       |
| `--port`     | `18001`                             | 监听端口       |
| `--dev`      | -                                   | 开发模式       |

## 部署

### 单文件 CLI 部署（推荐）

编译为独立可执行文件，无需 Node/Deno 运行时：

```bash
pnpm build               # 构建前端 dist/
deno task compile        # 编译 Linux 二进制 → bin/fr-graph
deno task compile:windows # 编译 Windows 二进制 → bin/fr-graph.exe
```

安装到系统 PATH：

```bash
bash scripts/install.sh
```

或手动分发 `bin/fr-graph` 到目标机器，直接运行：

```bash
./fr-graph serve --data-dir /path/to/systems
```

### 缓存管理

程序运行时会在平台缓存目录存储 workspace 状态：

- Linux: `~/.cache/fr-graph/`
- macOS: `~/Library/Caches/fr-graph/`
- Windows: `%LOCALAPPDATA%/fr-graph/Cache/`

清理缓存：

```bash
fr-graph cache clear
# 或通过 API
curl -X DELETE http://127.0.0.1:18001/api/cache
```

### Deno 源码部署

在已安装 Deno 的环境中直接运行源码：

```bash
deno task dev -- --data-dir /path/to/systems
```

## 数据格式

系统 JSON 文件遵循以下结构：

```json
{
  "name": "AircraftControl",
  "subsystems": [],
  "blocks": [
    {
      "name": "PID",
      "type_id": "continuous/pid",
      "config": {},
      "ports": [],
      "ui_data": { "x": 200, "y": 100 }
    }
  ],
  "connections": [
    { "src": { "path": "RefSource::output" }, "dst": { "path": "PID::setpoint" } }
  ],
  "exposed_inputs": [],
  "exposed_outputs": [],
  "ui_data": {}
}
```

`ui_data.x` 和 `ui_data.y` 设置节点的固定位置。未设置位置的节点将自动布局。

## API

该工具提供本地 HTTP API，默认运行在 `http://127.0.0.1:18001`。

### `GET /api/health`

返回服务状态与当前数据目录。

### `GET /api/system`

返回 Vue Flow 格式的系统图（节点 + 边），含自动布局。

### `GET /api/system/raw`

返回原始解析的 SystemData JSON。

### `GET /api/workspace` / `PUT /api/workspace`

读取/保存工作区快照（主题、面板状态）。

### `DELETE /api/cache`

清理所有缓存数据。

### `GET /api/events`

SSE 端点，数据目录中 JSON 文件变更时推送 `systemChanged` 事件。

## 开发

### 技术栈

- **运行时**：Deno（后端）、Node.js（仅前端构建）
- **后端**：Hono + Cliffy CLI
- **前端**：Vue 3 + Pinia + Vue Flow + Tailwind CSS
- **构建**：Vite + Tailwind CSS
- **打包**：`deno compile` 单文件可执行程序

### 项目结构

```text
toolkit/fly_ruler_graph/
├── server/        # Deno 服务端
│   ├── cli.ts     # CLI 入口（Cliffy）
│   ├── app.ts     # Hono HTTP 应用
│   ├── data.ts    # 系统数据加载与 Vue Flow 转换
│   ├── cache.ts   # 缓存目录管理
│   └── workspace.ts # 工作区持久化
├── tests/server/  # 服务端测试
├── scripts/       # 安装与工具脚本
│   └── install.sh # 一键安装脚本
├── src/           # Vue 前端
├── dist/          # 前端构建产物
├── bin/           # CLI 编译产物
├── deno.jsonc     # Deno 配置
└── package.json   # Node 前端依赖
```

### 常用命令

```bash
# 前端开发（HMR）
pnpm dev

# 启动后端 API
deno task dev -- --data-dir test_data

# 运行测试
deno task test

# 构建前端
pnpm build

# 编译 CLI
deno task compile        # Linux → bin/fr-graph
deno task compile:windows # Windows → bin/fr-graph.exe

# 安装到系统
bash scripts/install.sh
```

## 相关页面

- [Plot 工具](/guide/plot) — 仿真数据可视化
- [系统架构](/dev/architecture) — 架构总览
