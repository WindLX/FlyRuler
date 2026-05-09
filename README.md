# FlyRuler Plot

`fly_ruler_plot` 是 FlyRuler 的本地结果检查工具。它通过一个 Node 进程同时提供 Web 界面与数据 API，用于浏览、筛选和绘制仿真输出的 Parquet 数据。

## 功能概览

- 自动发现数据目录中的 Parquet 文件
- 读取批次列表、时间范围和变量结构
- 多图表联动浏览
- 拖拽变量构建曲线
- Node 单进程部署

## 使用

### 开发模式

```bash
cd toolkit/fly_ruler_plot
pnpm install
pnpm dev --data-dir ../../results_batch
```

### 生产模式

```bash
pnpm build
pnpm start --data-dir ../../results_batch
```

### CLI 参数

| 参数         | 默认值      | 说明                     |
| ------------ | ----------- | ------------------------ |
| `--data-dir` | `./data`    | 挂载的数据目录           |
| `--host`     | `127.0.0.1` | 监听地址                 |
| `--port`     | `5173`      | 监听端口                 |
| `--dev`      | `false`     | 启用 Vite 中间件开发模式 |

## 部署

当前推荐部署方式是本地单机部署，适合：

- 仿真开发调试
- 测试结果浏览
- 批量结果比对

部署流程：

1. 准备 Node 环境
2. 安装依赖
3. 指定数据目录
4. 启动服务

如果需要集成到团队环境，建议把数据目录挂载与服务启动脚本封装到单独的运维脚本中。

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

- Node.js
- TypeScript
- Express
- DuckDB Node API
- Vue 3
- Pinia
- ECharts
- Vite

### 项目结构

```text
toolkit/fly_ruler_plot/
├── server/        # Node + TypeScript 服务端
├── src/           # Vue 前端
├── public/        # 静态资源
└── dist/          # 构建产物
```

### 常用命令

```bash
pnpm install
pnpm dev --data-dir ../../results_batch
pnpm build
pnpm start --data-dir ../../results_batch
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
