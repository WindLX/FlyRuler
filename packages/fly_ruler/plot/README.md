# FlyRuler Plot

`fly_ruler_plot` 是 FlyRuler 的本地结果检查工具。它通过一个 Deno 进程同时提供
Web 界面与数据 API，用于浏览、筛选和绘制仿真输出的 Parquet 数据。
支持编译为单文件 CLI；普通查看无需 Node/Deno，外部 TS 脚本需要 PATH 中有 Deno，运行导出的 Python 需要 PyArrow/Matplotlib。

## 快速安装

```bash
# 下载最新发行的 Linux x86_64 二进制包；私有仓库需先用 gh auth login 登录有权限的账号
gh release download --repo WindLX/FlyRuler --pattern 'fr-plot-linux-x86_64.tar.gz'
tar -xzf fr-plot-linux-x86_64.tar.gz
install -Dm755 fr-plot/fr-plot ~/.local/bin/fr-plot

# 以下脚本在源码树内使用，不随 Release 分发
# 指定版本或自定义目录；--version 使用 Release tag（匿名下载仅适用于公开仓库）
sh scripts/install.sh --version v0.1.5 --dir ~/.local/bin

# 从本地源码树安装：--source 指向仓库根、包目录或本目录
# 优先用已构建的 bin/fr-plot，缺失时执行 just build；--no-build 表示缺失即报错
sh scripts/install.sh --source /path/to/FlyRuler

# 卸载可执行文件，保留用户缓存和数据
sh scripts/install.sh --uninstall
```

Plot 独立于 `pip install fly-ruler`。Windows 从同一 GitHub Release 下载 `fr-plot-windows-x86_64.zip`，解压并将程序目录加入 PATH。完整安装、使用与排障见[Plot 指南](../../../docs/guide/components/plot.md)；本地脚本支持 `--source`、`--help` 与 `--dry-run`。

安装后可直接使用：

```bash
fr-plot serve --data-dir /path/to/results
fr-plot cache clear
fr-plot script init analysis  # 离线生成类型、示例和 deno task check 配置
```

优先用 `fr-plot script init <目录>` 从已安装二进制离线获得匹配版本的类型、示例和 Deno 检查配置；已有同名文件不会被覆盖。用户脚本使用 `import type { PlotScript } from './plot-api.ts'`。渐进式编写流程见[脚本教程](../../../docs/guide/components/plot-scripting.md)。

用 `fr-plot script init analysis` 获取类型与示例，再通过 `--script` 关联入口；左侧脚本活动栏打开支持多文件页签的 Monaco 编辑面板。脚本支持相邻本地辅助模块，失败保留原视图，图表属性编辑不改写 TS；代码保存直接写回关联文件，修订冲突保留草稿。Python 导出目录内执行 `python -m pip install -r requirements.txt`，然后 `python plot.py --output figure.png`。

## 功能概览

- 递归发现数据目录及子目录中的 Parquet 文件，按相对路径区分同名文件
- 读取批次列表、时间范围和变量结构
- 多图表联动浏览
- 左侧 source/变量搜索过滤，勾选运行与变量立即构建曲线
- 外部 TS 视图配置、重跑和独立 JSON 快照
- 当前视图导出可编辑 Matplotlib Python，可携带完整原始数据
- 单文件 CLI 部署（无需 Node/Deno 运行时）
- Deno 单进程部署

## 使用

### 快速启动（编译后的 CLI）

```bash
cd packages/fly_ruler/plot
just setup               # 安装开发依赖
just build               # 构建前端和当前平台独立程序
./bin/fr-plot serve --data-dir /path/to/results
```

### 开发模式（前端 HMR + 后端 API）

需要同时启动前端和后端：

```bash
# 终端1：启动 Deno API 后端
deno task dev serve --data-dir /path/to/results

# 终端2：启动 Vite 前端（自动代理 /api 到后端）
pnpm dev
```

浏览器打开 `http://localhost:5173`，前端热更新由 Vite 提供，API 请求自动代理到 Deno 后端。

### CLI 命令

| 命令                  | 说明                 |
| --------------------- | -------------------- |
| `fr-plot serve`       | 启动服务（默认命令） |
| `fr-plot cache clear` | 清理缓存目录         |
| `fr-plot --version`   | 显示版本号           |
| `fr-plot --help`      | 显示帮助信息         |

### serve 参数

| 参数         | 默认值                              | 说明                                     |
| ------------ | ----------------------------------- | ---------------------------------------- |
| `--data-dir` | `results`（或 `DATA_DIR` 环境变量） | 挂载的数据目录                           |
| `--script` | 无 | 本地 TS 默认导出视图函数，需要外部 Deno |
| `--host`     | `127.0.0.1`                         | 监听地址                                 |
| `--port`     | `18000`                             | 监听端口                                 |
| `--dev`      | `false`                             | 开发模式：静态资源禁用缓存，错误附带堆栈 |

## 部署

### 单文件 CLI 部署（推荐）

编译为独立可执行文件，无需 Node/Deno 运行时：

```bash
just build               # 原生构建：Linux/macOS 为 bin/fr-plot，Windows 为 bin/fr-plot.exe
```

安装到系统 PATH：

```bash
sh scripts/install.sh --source .    # 安装上一步构建的本地二进制
```

或手动分发 `bin/fr-plot` 到目标机器，直接运行：

```bash
./fr-plot serve --data-dir /path/to/results
```

### 缓存管理

程序运行时会在平台缓存目录存储 workspace 状态：

- Linux: `~/.cache/fr-plot/`
- macOS: `~/Library/Caches/fr-plot/`
- Windows: `%LOCALAPPDATA%/fr-plot/Cache/`

清理缓存：

```bash
fr-plot cache clear
# 或通过 API
curl -X DELETE http://127.0.0.1:18000/api/cache
```

### Deno 源码部署

在已安装 Deno 的环境中直接运行源码：

```bash
deno task dev serve --data-dir /path/to/results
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

该工具的 Deno 服务同时提供浏览器界面与本地 HTTP API。

### `GET /api/health`

返回服务状态与当前挂载的数据目录。

### `GET /api/files`

返回当前数据目录下的可用数据集列表。

### `GET /api/catalog/structure?sourceId=...`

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

### `DELETE /api/cache`

清理所有缓存数据。

### `GET /api/workspace` / `PUT /api/workspace`

读取 `{ view, warnings }` / 保存共享 `PlotView`（轨迹、时间规则、图表布局、样式及数值轴范围）。新文件名后缀为 `.view-v1.json`，旧快照不迁移且保持原样。

## 开发

### 技术栈

- **运行时**：Deno（后端）、Node.js（仅前端构建）
- **后端**：Hono + DuckDB Node API + Cliffy CLI
- **前端**：Vue 3 + Pinia + ECharts
- **构建**：Vite + Tailwind CSS
- **打包**：`deno compile` 单文件可执行程序

### 项目结构

```text
packages/fly_ruler/plot/
├── server/        # Deno 服务端
│   ├── cli.ts     # CLI 入口（Cliffy）
│   ├── app.ts     # Hono HTTP 应用
│   ├── data.ts    # DuckDB 查询引擎
│   ├── workspace.ts # 工作区持久化
│   └── cache.ts   # 缓存目录管理
├── tests/         # 服务端测试
│   └── server/
├── scripts/       # 安装与工具脚本
│   └── install.sh # 一键安装脚本
├── src/           # Vue 前端
├── public/        # 静态资源
├── dist/          # 前端构建产物
├── bin/           # CLI 编译产物
├── deno.jsonc     # Deno 配置
└── package.json   # Node 前端依赖
```

## 能力边界

当前版本明确不包含以下能力：

- Python Web 服务依赖
- SQL 自定义表达式面板
- 远程多用户数据服务
- 权限管理

## 与其他项目的关系

- 数据通常由 `fly_ruler_std.runtime.record.Recorder` 产出
- 数据语义来自 `fly_ruler_core` + `fly_ruler_std` 的模型结构
- 正式使用文档见[Plot 指南](../../../docs/guide/components/plot.md)
