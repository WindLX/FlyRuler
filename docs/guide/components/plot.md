# plot：把记录读成曲线

`fr-plot` 是 Deno + TypeScript + Vue 3 应用，读取数据目录里的 Parquet 记录，在浏览器中按变量构建曲线，并保存图表布局与曲线样式。一个 Deno 进程同时提供 Web 界面与数据接口，经 `deno compile` 发行单文件可执行程序。后端用 Hono 提供 HTTP 与 SSE，数据查询走 DuckDB（`@duckdb/node-api`，原生库随发行包分发），请求校验用 zod，前端图表用 ECharts。

它只读已经落盘的数据，不参与建模与仿真执行；记录由 std 侧的 `Recorder.save()` 产出，文件结构与列名规则见[记录与回读](../runtime/recording.md)。

## 用途

| 你想要的能力 | 入口 |
| --- | --- |
| 浏览数据目录里的记录 | 启动 `fr-plot serve`，浏览器打开默认地址 `http://127.0.0.1:18000` |
| 看一个文件有哪些批次、时间范围与变量 | 数据源库面板；对应 `GET /api/catalog/:sourceId` |
| 把变量拖成曲线 | 从数据源库把变量加入比较篮，再创建图表画布上的图表卡片 |
| 比较不同批次或不同记录文件 | 比较篮与多图表联动 |
| 保存布局、曲线颜色与视图范围 | 工作区快照自动写入平台缓存目录；对应 `GET /api/workspace` 与 `PUT /api/workspace` |
| 用脚本复用同一批数据 | `GET /api/catalog`、`POST /api/series/query` 等 HTTP 接口 |
| 清理缓存中的工作区快照 | `fr-plot cache clear` |

plot 不生成数据，也不推断变量的物理含义：变量树按列名解析，列名规则由记录侧决定。

## 安装

`fr-plot` 以独立二进制分发：每个平台的 Release 里各有 `fr-plot-<平台>.tar.gz`（Windows 是 `.zip`），随 Release 一起发布的 `install-plot.sh` 负责把它装到用户空间。

```bash
curl -fsSL https://raw.githubusercontent.com/WindLX/FlyRuler/main/packages/fly_ruler/plot/scripts/install.sh | bash
```

脚本按 `uname` 判断系统与架构，从 GitHub Release 下载对应的 `fr-plot-<系统>-<架构>.tar.gz`，取出其中的 `fr-plot` 装进 `~/.local/bin`：

| 选项               | 作用                                            |
| ------------------ | ----------------------------------------------- |
| `--version vX.Y.Z` | 取指定版本的 Release 资产；默认 `latest`        |
| `--source DIR`     | 从本地源码树安装，不下载 Release 资产           |
| `--no-build`       | 配合 `--source`：只用已构建的二进制，缺失即报错 |
| `--prefix DIR`     | 装到 `DIR/bin`；默认 `~/.local`                 |
| `--dir BIN_DIR`    | 直接指定可执行文件目录                          |
| `--uninstall`      | 只删除该目录里的 `fr-plot`，缓存与用户数据保留  |
| `--dry-run`        | 只打印下载地址与目标路径，不下载、不构建        |
| `--help`           | 打印用法                                        |

平台：Linux x86_64 官方验证；Linux arm64、macOS x86_64 与 arm64 由 CI 构建、尚未实测；Windows 用户从 Release 下载 `fr-plot-windows-x86_64.zip`，解压后直接运行 `fr-plot.exe`。

改工具源码时可以用 `--source` 直接从本地仓库安装：`DIR` 可以是仓库根、包目录或工具目录，脚本体认含 `justfile` 与 `version.json` 的那一层，优先使用已构建的 `bin/fr-plot`，没有就用 `just build` 现场构建（要求 PATH 里有 `just`）。`--source` 与 `--version` 互斥，`--no-build` 只与 `--source` 一起用，`--dry-run` 只打印计划、不构建也不写入；源码安装的目标版本号取自工具目录的 `version.json`。

```bash
# 从仓库根安装（自动定位到 packages/fly_ruler/plot）
sh packages/fly_ruler/plot/scripts/install.sh --source /path/to/FlyRuler

# 只用已经构建好的二进制，不在安装时构建
sh packages/fly_ruler/plot/scripts/install.sh --source /path/to/FlyRuler --no-build
```

改工具源码时才需要从源码构建：

```bash
cd packages/fly_ruler/plot
just setup            # pnpm install
just build            # 先构建前端 dist/，再编译出 bin/fr-plot
```

从源码构建后直接运行 `packages/fly_ruler/plot/bin/fr-plot`（Windows 下 `just build` 写出 `bin/fr-plot.exe`），见[首个完整任务](../quickstart.md)。

## 使用范式

从记录文件到浏览器出图的完整流程：

```bash
# 1. 生成记录：std 侧 Recorder.save() 写出 <stem>.parquet 与 <stem>_metadata.json
#    例如 results/hybrid_recording/numpy/recording/hybrid_recording.parquet

# 2. 启动服务（在仓库根执行）
fr-plot serve --data-dir results/hybrid_recording/numpy/recording --port 8002

# 3. 浏览器打开 http://127.0.0.1:8002

# 4. 在数据源库选中 hybrid_recording，把变量加入比较篮，再创建图表

# 5. 退出服务后清理工作区缓存
fr-plot cache clear
```

`--data-dir` 的取值顺序是命令行选项 `--data-dir`、环境变量 `DATA_DIR`、字面量 `results`，相对路径以当前工作目录为基准解析。`--host` 默认 `127.0.0.1`，`--port` 默认 `18000`，不带子命令时等价于 `fr-plot serve`。

服务只扫描数据目录顶层的 `.parquet`，同目录存在同名的 `<stem>_metadata.json` 时一并读取。目录监听同样不递归子目录：顶层 `.parquet` 出现或变化后，服务经 SSE 推送 `catalogChanged`，浏览器自动重新加载目录，写入有 300ms 去抖。

工作区快照（图表布局、曲线样式、批次选择与面板状态）按数据目录隔离，存到平台缓存目录的 `workspaces/` 下，文件名取自数据目录绝对路径的 SHA-1 前 12 位。Linux 缓存目录是 `$XDG_CACHE_HOME/fr-plot`，未设置时落到 `~/.cache/fr-plot`；macOS 是 `~/Library/Caches/fr-plot`；Windows 是 `%LOCALAPPDATA%/fr-plot/Cache`。

## 示例

- `packages/fly_ruler/plot/scripts/generate_test_data.py`：生成两批次各 100 步的 `test_data.parquet` 与 `test_data_metadata.json`，覆盖 `x:`、`y:`、`u:`、`p:`、`effect:` 五类列，可直接指向它验证界面
- `packages/fly_ruler/plot/README.md`：命令、缓存位置与部署方式
- `packages/fly_ruler/examples/std/record.py`：用 `std` 的 `Recorder.record_batch` 批量写出 `batch_data.parquet` 与 `batch_data_metadata.json`，可直接作为 `--data-dir`
- [首个完整任务](../quickstart.md)：记录生成与 `fr-plot serve --port 8002` 的完整命令
- [记录与回读](../runtime/recording.md)：`Recorder.save()` 的产物结构与列名规则

用生成脚本造一份数据再出图：

```bash
python packages/fly_ruler/plot/scripts/generate_test_data.py results/plot_demo
fr-plot serve --data-dir results/plot_demo
```

脚本接受一个输出目录参数；不传时写到相对当前目录的 `tests/server/test-data`，在 `packages/fly_ruler/plot` 下运行即落到 `packages/fly_ruler/plot/tests/server/test-data`。

在仓库根目录运行 `python packages/fly_ruler/examples/std/record.py --output results/plot_demo` 可以直接生成一份可加载的记录：省略 `--output` 时它把 Parquet 与编译缓存写进临时目录并打印路径，示例固定用 CasADi 后端（需要安装 CasADi）；`just test-examples` 会连同其余示例一起验证。

服务起来后可以不走界面直接读接口：

```bash
curl http://127.0.0.1:18000/api/health
curl -X POST http://127.0.0.1:18000/api/series/query \
  -H 'Content-Type: application/json' \
  -d '{"selections":[{"sourceId":"test_data","batch":0,"column":"y:position"}],"maxPoints":500}'
```

## 排障

| 现象 | 先查什么 |
| --- | --- |
| 看不到任何批次 | `--data-dir` 是否指向记录输出目录；文件是否为该目录顶层的 `.parquet` |
| 子目录里的文件读不到 | 目录扫描与监听都不递归，把 Parquet 放到数据目录顶层 |
| 变量列表为空 | 列名要写成 `category:path` 或 `category:path[index]`（如 `y:position`、`x:Root.plant::x[0]`）；没有 `:` 的列以及 `batch`、`step`、`time` 都不进入变量树 |
| 数据更新后界面没变 | 只有顶层 `.parquet` 的变化会触发 `catalogChanged`，且有 300ms 去抖；写入完成后稍等或手动刷新目录 |
| 曲线点数比记录少 | 服务端按 `maxPoints` 降采样，省略时前后端都用默认值 1600 |
| 端口被占用 | 换 `--port`，默认 18000 |
| 工作区设置丢失 | 快照只存在平台缓存目录里；`fr-plot cache clear` 会一并清掉 |
| 元数据或模型信息没显示 | 确认同目录存在 `<stem>_metadata.json`，且文件名与 Parquet 的 stem 一致 |

## 相关页面

- [plot 实现](../../dev/components/plot.md)：架构、公开接口与扩展
- [记录与回读](../runtime/recording.md)：`Recorder.save()` 产出的文件
- [首个完整任务](../quickstart.md)：从仿真到浏览器出图
- [开发者手册](../../dev/index.md)：分层与验证入口
