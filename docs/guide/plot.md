# Plot 工具

`fly_ruler_plot` 是本地数据可视化工具，用于读取 Recorder 输出的 Parquet 文件并在浏览器中交互式分析；也支持通过 WebSocket 接收 `Recorder` 的实时 live samples。

## 快速安装

```bash
cd toolkit/fly_ruler_plot
just setup
just build               # 构建前端 dist/ 后编译 bin/fr-plot

# 2. 安装到系统 PATH
bash scripts/install.sh

# 卸载
bash scripts/install.sh --uninstall
```

## 启动

### 快速启动（单文件 CLI）

```bash
cd toolkit/fly_ruler_plot
just build
./bin/fr-plot serve --data-dir ../../packages/fly_ruler_std/results_batch
```

### 开发模式（前端 HMR + 后端 API）

需要同时启动前后端：

```bash
# 终端1：启动 Deno 后端
just dev-server -- --data-dir ../../packages/fly_ruler_std/results_batch

# 终端2：启动 Vite 前端（自动代理 /api → 后端）
just dev-web
```

浏览器打开 `http://localhost:5173`。

### CLI 命令

| 命令                  | 说明                 |
| --------------------- | -------------------- |
| `fr-plot serve`       | 启动服务（默认命令） |
| `fr-plot cache clear` | 清理缓存目录         |
| `fr-plot --version`   | 显示版本号           |
| `fr-plot --help`      | 显示帮助信息         |

### serve 参数

| 参数         | 默认值                              | 说明           |
| ------------ | ----------------------------------- | -------------- |
| `--data-dir` | `results`（或 `DATA_DIR` 环境变量） | 挂载的数据目录 |
| `--host`     | `127.0.0.1`                         | 监听地址       |
| `--port`     | `18000`                             | 监听端口       |
| `--dev`      | -                                   | 开发模式       |

## 基本操作

1. **加载数据**：工具启动后自动扫描 `--data-dir` 中的 Parquet 文件，列出可用数据集；支持多源交叉比较
2. **浏览变量**：左侧变量树按 `x:`、`y:`、`u:` 等前缀分类，点击展开查看各信号
3. **选择变量到 Basket**：点击变量旁的"加入 Basket"按钮，将变量加入对比篮
4. **创建图表**：在 Basket 面板中选中曲线后点击"添加到选中图表"或"新建图表"
5. **多图管理**：支持可拖动/可调整大小的多图表网格布局（12 列，行高 72px）
6. **图表联动**：所有图表之间自动联动缩放/平移（通过 ECharts connect 实现）
7. **检查器面板**：选中图表后右侧抽屉可编辑图表标题，每根曲线可独立设置颜色、线型（实线/虚线/点线）、线宽（0.5-4）和可见性
8. **时间范围**：每个图表内置 datazoom 滑块
9. **文件同步**：工具运行时自动监视 `--data-dir` 中 Parquet 文件的变化（新建/修改/删除），通过 SSE 推送刷新目录和图表数据
10. **实时曲线**：`LivePlotSink` / `AsyncLivePlotSink` 可通过 `/api/live/ws` 推送正在仿真的行数据，前端把 live source 当成普通数据源展示
11. **工作区自动持久化**：所有图表布局、曲线设置、UI 状态每 180ms 自动保存到本地缓存目录，下次打开自动恢复。支持工作区自动迁移（旧 `.runtime/workspaces/` → 新缓存目录）

## 缓存管理

程序运行时会在平台缓存目录存储 workspace 状态：

- Linux: `~/.cache/fr-plot/workspaces/{datadir_sha1}.json`
- macOS: `~/Library/Caches/fr-plot/workspaces/{datadir_sha1}.json`
- Windows: `%LOCALAPPDATA%/fr-plot/Cache/workspaces/{datadir_sha1}.json`

首次访问时自动从旧的 `.runtime/workspaces/` 路径迁移。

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

| 列名                                   | 说明               |
| -------------------------------------- | ------------------ |
| `batch`                                | 批次索引           |
| `step`                                 | 步号               |
| `time`                                 | 仿真时间           |
| `x:*`, `y:*`, `u:*`, `p:*`, `effect:*` | 按前缀组织的信号列 |

列命名必须遵循 [Modeling Conventions](/guide/conventions) 中的规则。

## 实时数据

实时查看不依赖“边写 Parquet 边读取”。Parquet 仍是归档和离线分析格式；实时曲线通过 WebSocket 推送行数据：

```python
from fly_ruler_std.runtime import AsyncLivePlotSink, AsyncRecorder

sink = AsyncLivePlotSink(
    url="ws://127.0.0.1:18000/api/live/ws",
    source_id="px4_hil",
)

async with AsyncRecorder(model, output_dir="./results", live_sink=sink) as recorder:
    recorder.record_nowait(step=i, time=t, x=x, xd=xd, u=u, y=y)
```

Plot server 会在内存中维护 live source 的环形缓冲。前端支持暂停 live append、follow latest 窗口和清空本地 live 曲线缓存。需要保存实验结果时仍应调用 `Recorder.save()`。

## API

Plot 工具提供本地 HTTP API 和 live WebSocket API，完整文档见 [Plot HTTP API](/api/plot-api)。

## 相关页面

- [Recorder](/guide/runtime/recorder)
- [Simulation Loop](/guide/runtime/loop)
- [Modeling Conventions](/guide/conventions)
- [Plot 开发](/dev/plot-dev)
