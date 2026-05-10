# FlyRuler Plot

`fly_ruler_plot` 是 FlyRuler 的本地结果检查工具。它通过一个 Deno 进程同时提供
Web 界面与数据 API，用于浏览、筛选和绘制仿真输出的 Parquet 数据。
支持编译为单文件 CLI 可执行程序，无需依赖即可运行。

## 功能概览

- 自动发现数据目录中的 Parquet 文件
- 读取批次列表、时间范围和变量结构
- 多图表联动浏览
- 拖拽变量构建曲线
- 单文件 CLI 部署（无需 Node/Deno 运行时）
- Deno 单进程部署

## 使用

### 快速启动（编译后的 CLI）

```bash
cd toolkit/fly_ruler_plot
pnpm build               # 构建前端
deno task compile        # 编译为单文件
./bin/fly-ruler-plot --data-dir ../../results_batch
```

### 开发模式（前端 HMR + 后端 API）

需要同时启动前端和后端：

```bash
# 终端1：启动 Deno API 后端
deno task dev -- --data-dir ../../results_batch

# 终端2：启动 Vite 前端（自动代理 /api 到后端）
pnpm dev
```

浏览器打开 `http://localhost:5173`，前端热更新由 Vite 提供，API 请求自动代理到 Deno 后端。

### 生产模式

```bash
pnpm build
deno task dev -- --data-dir ../../results_batch
```

### CLI 参数

| 参数         | 默认值      | 说明           |
| ------------ | ----------- | -------------- |
| `--data-dir` | `./results` | 挂载的数据目录 |
| `--host`     | `127.0.0.1` | 监听地址       |
| `--port`     | `5173`      | 监听端口       |
| `--version`  | -           | 显示版本号     |
| `--help`     | -           | 显示帮助信息   |

## 部署

### 单文件 CLI 部署（推荐）

编译为独立可执行文件，无需 Node/Deno 运行时：

```bash
pnpm build               # 构建前端 dist/
deno task compile        # 编译 Linux 二进制 → bin/fly-ruler-plot
deno task compile:windows # 编译 Windows 二进制 → bin/fly-ruler-plot.exe
```

分发 `bin/fly-ruler-plot` 到目标机器，直接运行：

```bash
./fly-ruler-plot --data-dir /path/to/results
```

### Deno 源码部署

在已安装 Deno 的环境中直接运行源码：

```bash
deno task dev -- --data-dir /path/to/results
```

适合：

- 仿真开发调试
- 测试结果浏览
- 批量结果比对
- 无需额外依赖的轻量部署

## 数据目录要求

每个 `.parquet` 文件会被视为一个数据集。推荐列结构如下：

- `batch`
- `step`
- `time`
- `category:name`
- `category:name[index]`

示例：

- `x:plant.x[0]`
- `x:plant.x[1]`
- `y:position`
- `u:control_input`

如果同目录存在 `<stem>_metadata.json`，工具会一并读取其元数据。

## API

虽然该工具主要面向浏览器使用，但其 Node 服务也提供稳定的本地 HTTP API。

### `GET /api/health`

返回服务状态与当前挂载的数据目录。

### `GET /api/files`

返回当前数据目录下的可用数据集列表。

### `GET /api/structure/:filename`

返回指定数据集的：

- 批次列表
- 时间范围
- 变量树
- 全部列名

### `POST /api/data`

按批次、时间范围和列名查询数据，并在服务端做基础降采样。

请求体字段：

- `filename`
- `batch_idx`
- `columns`
- `t_start`
- `t_end`
- `max_points`

## 开发

### 技术栈

- **运行时**：Deno（后端）、Node.js（仅前端构建）
- **后端**：Hono + DuckDB Node API
- **前端**：Vue 3 + Pinia + ECharts
- **构建**：Vite + Tailwind CSS
- **打包**：`deno compile` 单文件可执行程序

### 项目结构

```text
toolkit/fly_ruler_plot/
├── server/        # Deno 服务端
│   ├── cli.ts     # CLI 入口与参数解析
│   ├── app.ts     # Hono HTTP 应用
│   ├── data.ts    # DuckDB 查询引擎
│   └── workspace.ts # 工作区持久化
├── src/           # Vue 前端
├── public/        # 静态资源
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
deno task dev -- --data-dir ../../results_batch
# 或：pnpm backend -- --data-dir ../../results_batch

# 构建前端
pnpm build

# 编译 CLI（单文件可执行程序）
deno task compile        # Linux
deno task compile:windows # Windows

# 编译并运行
pnpm preview
```

## 能力边界

当前版本明确不包含以下能力：

- Python Web 服务依赖
- SQL 自定义表达式面板
- 远程多用户数据服务
- 权限管理

## 与其他项目的关系

- 数据通常由 `fly_ruler_std.runtime.Recorder` 产出
- 数据语义来自 `fly_ruler_core` + `fly_ruler_std` 的模型结构
- 正式使用文档请参考 `fly_ruler_docs`
