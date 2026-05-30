# Plot 工具

`fly_ruler_plot` 是本地数据可视化工具，用于读取 Recorder 输出的 Parquet 文件并在浏览器中交互式分析。

## 快速安装

```bash
cd toolkit/fly_ruler_plot

# 1. 编译二进制
pnpm build               # 构建前端 dist/
deno task compile        # 编译 → bin/fr-plot

# 2. 安装到系统 PATH
bash scripts/install.sh

# 卸载
bash scripts/install.sh --uninstall
```

## 启动

### 快速启动（单文件 CLI）

```bash
cd toolkit/fly_ruler_plot
pnpm build                        # 构建前端
deno task compile                 # 编译为单文件
./bin/fr-plot serve --data-dir ../../packages/fly_ruler_std/results_batch
```

### 开发模式（前端 HMR + 后端 API）

需要同时启动前后端：

```bash
# 终端1：启动 Deno 后端
deno task dev -- --data-dir ../../packages/fly_ruler_std/results_batch

# 终端2：启动 Vite 前端（自动代理 /api → 后端）
pnpm dev
```

浏览器打开 `http://localhost:5173`。

### CLI 命令

| 命令                   | 说明                 |
| ---------------------- | -------------------- |
| `fr-plot serve`        | 启动服务（默认命令） |
| `fr-plot cache clear`  | 清理缓存目录         |
| `fr-plot --version`    | 显示版本号           |
| `fr-plot --help`       | 显示帮助信息         |

### serve 参数

| 参数         | 默认值                              | 说明           |
| ------------ | ----------------------------------- | -------------- |
| `--data-dir` | `results`（或 `DATA_DIR` 环境变量） | 挂载的数据目录 |
| `--host`     | `127.0.0.1`                         | 监听地址       |
| `--port`     | `18000`                             | 监听端口       |
| `--dev`      | -                                   | 开发模式       |

## 基本操作

1. **加载数据**：工具启动后自动扫描 `--data-dir` 中的 Parquet 文件，列出可用数据集
2. **浏览变量**：左侧变量树按 `x:`、`y:`、`u:` 等前缀分类，点击展开查看各信号
3. **绘制曲线**：将变量从树中拖入图表区域，自动绘制时间曲线
4. **多图管理**：支持多图表网格布局，拖动边缘调整大小
5. **曲线样式**：点击图例可修改颜色、线型、线宽和可见性
6. **时间范围**：底部滑块可选择显示的时间区间
7. **工作区记忆**：布局和曲线设置自动保存在系统缓存目录中，下次打开自动恢复

## 缓存管理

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

## 技术栈

- 后端：Deno + Hono + TypeScript + DuckDB（原生 Parquet 查询）
- CLI 框架：Cliffy
- 前端：Vue 3 + Pinia + ECharts
- 打包：`deno compile` 单文件 CLI，无需运行时依赖

## 数据要求

Recorder 生成的 Parquet 文件需包含以下列：

| 列名                                    | 说明               |
| --------------------------------------- | ------------------ |
| `batch`                                 | 批次索引           |
| `step`                                  | 步号               |
| `time`                                  | 仿真时间           |
| `x:*`, `y:*`, `u:*`, `p:*`, `monitor:*` | 按前缀组织的信号列 |

列命名必须遵循 [Modeling Conventions](/guide/conventions) 中的规则。

## API

Plot 工具提供了本地 HTTP API，完整文档见 [Plot HTTP API](/api/plot-api)。

## 相关页面

- [Recorder](/guide/runtime/recorder)
- [Modeling Conventions](/guide/conventions)
- [Plot 开发](/dev/plot-dev)
