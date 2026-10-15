# plot：把记录读成曲线

`fr-plot` 是 Deno + TypeScript + Vue 3 应用，读取数据目录里的 Parquet 记录，在浏览器中按变量构建曲线，并保存图表布局与曲线样式。一个 Deno 进程同时提供 Web 界面与数据接口，经 `deno compile` 发行单文件可执行程序。后端用 Hono 提供 HTTP 与 SSE，数据查询走 DuckDB（`@duckdb/node-api`，原生库随发行包分发），请求校验用 zod，前端图表用 ECharts。界面与 graph 共用同一套设计 token 与基础组件，两者的字号、配色与面板样式保持一致。

它只读已经落盘的数据，不参与建模与仿真执行；记录由 std 侧的 `Recorder.save()` 产出，文件结构与列名规则见[记录与回读](../runtime/recording.md)。

## 用途

| 你想要的能力 | 入口 |
| --- | --- |
| 浏览数据目录里的记录 | 启动 `fr-plot serve`，浏览器打开默认地址 `http://127.0.0.1:18000` |
| 看一个文件有哪些批次、时间范围与变量 | 左侧数据源卡片；对应 `GET /api/catalog` 与 `GET /api/catalog/structure?sourceId=...` |
| 自己决定画面板，再把变量放进面板 | 工具栏“新建图表”建空图，点选图表后从左侧点变量加入 |
| 比较不同批次或不同记录文件 | 卡片内选择批次，Ctrl/Cmd 点选多个图表后一次加入多条曲线 |
| 保存布局、曲线颜色与视图范围 | 快照自动写入平台缓存目录；对应 `GET /api/workspace` 与 `PUT /api/workspace` |
| 用脚本复用同一比较视图 | 外部 TS 默认导出 `PlotScript`；CLI `--script` 与右侧脚本区共用入口 |
| 从曲线回到模型端口 | 右侧曲线卡展开端口详情；对应 `GET /api/artifact` 与 `GET /api/artifact/ports?sourceId=...` |
| 导出科研图并继续精修 | 右侧“导出”分区：保存快照或导出 Matplotlib Python，可携带原始数据 |
| 清理缓存中的工作区快照 | `fr-plot cache clear` |

plot 不生成数据，也不推断变量的物理含义：变量树按列名解析，列名规则由记录侧决定；端口信息来自编译产物，只在记录能关联到产物时显示。

## 安装

`fr-plot` 以独立二进制分发：Release 提供 `fr-plot-<平台>.tar.gz`（Windows 是 `.zip`），包内只有程序与 `LICENSE`，不附带安装脚本。下载后解压并将程序目录加入 PATH，或在 Linux x86_64 安装到用户目录：

```bash
# 私有仓库需先用 gh auth login 登录有仓库权限的账号
gh release download --repo WindLX/FlyRuler --pattern 'fr-plot-linux-x86_64.tar.gz'
tar -xzf fr-plot-linux-x86_64.tar.gz
install -Dm755 fr-plot/fr-plot ~/.local/bin/fr-plot
```

可在 `gh release download` 后加 `vX.Y.Z` 下载指定版本。Windows 下载 `fr-plot-windows-x86_64.zip`，解压后运行 `fr-plot.exe`；其他平台以目标 Release 的实际附件为准。

源码树保留 `packages/fly_ruler/plot/scripts/install.sh`，支持下列选项。其 Release 下载模式使用匿名 GitHub 地址，仅适用于公开仓库；私有资产使用上面的授权下载方式，或用 `--source` 安装本地构建：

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

```bash
fr-plot serve --data-dir results --port 18000
# 或关联脚本工作区：
fr-plot script init analysis
fr-plot serve --data-dir results --script analysis/comparison.ts
```

打开服务地址后，左侧活动栏控制数据源、脚本、日志和检查器。顶栏“工作区”集中提供 JSON 快照保存/恢复及 Matplotlib Python 导出；“新建图表”添加并选中一个面板。

### 选择数据与曲线

数据源按相对目录组织为紧凑列表，source 搜索匹配相对路径、文件名及显示名称；变量搜索独立过滤当前数据源的完整变量名。搜索清空或没有结果都不会取消已绘制曲线。选择数据源时加载批次，单 batch 无需额外操作，多 batch 可点击批次按钮切换比较对象。

变量按类别、变量组和分量折叠，长列表只挂载可见卡片。关联端口的卡片显示数据类型、维度、单位和描述，与 Graph 使用同一套卡片排版。点击标量变量或向量分量加入当前选中图表；没有图表时创建首个图表。再次点击高亮变量从所选图表移除对应 source/batch 的曲线，不影响其它运行的同名变量。

### 图表与检查器

中央图表可移动、调整大小、全屏及解除时间轴联动。右侧检查器只编辑当前图表的标题、坐标轴、图例、曲线名称、颜色、线型、线宽和所属图表。左右纵轴分别保存标题及数值范围，右轴曲线实际使用第二纵轴，Python 导出保持相同设置。轴范围留空时自动取值。

目录监听递归处理 Parquet 和 metadata 变化，刷新对应查询缓存并提示新增或删除结果。新增数据不触发脚本；脚本入口及本地辅助模块变化只提示修改，由用户手动重跑。

### 从曲线回到模型端口

记录文件里只有编译时写下的 `artifact_key`、后端名与执行顺序，没有端口声明；端口信息在编译产物的系统 IR 里。plot 在数据目录附近寻找产物、按 `artifact_key` 定位对应清单，再把列名匹配到端口，因此同一条曲线既能看数值，也能看到它出自哪个编译单元的哪个端口、维数、单位与流形。

关联状态有三种，界面上不会把推断说成确定：

| 状态 | 含义 |
| --- | --- |
| 精确关联 | 按 `artifact_key` 唯一命中产物，且清单里的校验和与 IR 一致；列名与端口短名或路径直接对上 |
| 推断关联 | 只能靠后端名与维数推断产物，或校验和不匹配；列名只对上了类别，且该类别下宿端口唯一 |
| 未关联模型 | 找不到产物根、记录没有 `artifact_key`，或列名无法唯一对应端口 |

产物根按下列顺序取第一个存在的：请求里显式给出的 `root` 参数、工作区里保存的 `artifactRoots`、启动时的 `--artifact`，然后沿着记录所在目录向上最多三层找同级 `artifacts` 目录，最后从数据目录推导（依次尝试 `<数据目录>/artifacts`、它的上一级、上上级与 `build/flyruler`）。同一个产物根下有多个编译单元时按修改时间取最新的一份。

端口详情在两个位置出现：左侧变量树叶子上的精简标签（数据类型、维数、单位加可信度），以及右侧曲线卡展开后的完整端口卡（端口路径、类别、维数、单位、流形与表示、描述、参数默认值）。找不到对应端口时，卡片会说明原因，而不是留空。

### 外部 TS 配置

自己创建脚本的完整流程见[脚本绘图教程](plot-scripting.md)：离线初始化、接口导入、第一条曲线、多运行比较和时间对齐。先执行 `fr-plot script init analysis` 可直接获得匹配当前工具的类型文件与示例，无需启动服务下载。

脚本功能需要 PATH 中有外部 Deno，普通查看和导出 Python 代码不需要 Deno。`fr-plot script init` 生成类型与示例；左侧活动栏的脚本入口打开底部编辑器，也可以继续使用外部编辑器。脚本默认导出函数，接收数据目录、source 元数据和完整 batch/变量结构，返回完整有类型的 `PlotView`；使用 `filter` 按路径或完整变量名选择，也可直接指定轨迹。

```bash
fr-plot serve --data-dir results --script analysis/comparison.ts
```

CLI 指定关联脚本，GUI 重跑该脚本，不提供路径输入。每次重新类型检查并在新的 Deno 子进程中运行，支持相邻本地辅助模块；首版不解析远程或 npm 模块。子进程只能读脚本目录、数据目录与临时目录，只能写结果文件，没有网络、环境变量与 FFI 权限。单次运行默认 60 秒超时，`--script-timeout <毫秒>` 可以调大或调小；超时会杀掉子进程，界面标出超时而不是一直转圈。类型、语法、执行、配置失败时保留原视图并显示错误，标准输出与标准错误各截断到 4 KB 后显示在脚本区，便于排查。默认缺失项跳过并列出警告，设置 `missing: 'strict'` 则拒绝整个候选视图。GUI 的图表属性编辑不改写原 TS；代码编辑器的保存按钮会写回关联文件，重跑脚本会按脚本逻辑重建完整视图。启动时指定脚本优先于自动恢复快照；脚本失败保留已恢复视图。

默认使用原始 time。脚本按轨迹配置时间：`{ origin: 'raw', offset: 0 }` 保留原始时间；`{ origin: 'start', offset: 0 }` 按该 batch 完整数据首个时间归零；`{ origin: 'event', eventTime: 12.5, offset: 0 }` 将给定原始事件时刻对齐到零。统一规则是“显示时间 = 原始时间 − 锚点 + 偏移”，不自动搜索阈值事件。字段清单与校验规则见[脚本 API](../../dev/components/plot-script-api.md)。

### Matplotlib Python 导出

在顶栏“工作区”中输入服务器上的目标目录并导出，生成 `plot.py`、`view.json`、`requirements.txt` 和运行说明。默认数据路径相对于导出脚本目录；勾选“携带所用原始数据”会复制实际引用的完整 Parquet 到 `data/`，保留子目录并去重，整个导出目录可搬迁。

```bash
cd plot-export
python -m pip install -r requirements.txt
python plot.py --output figure.png
```

代码使用 PyArrow 读取完整原始数据，按 batch 筛选和时间排序，再用 Matplotlib GridSpec 复现布局、样式、图例、轴范围及时间变换。显示降采样不会影响导出的点数，轴范围只限制可见范围，不裁剪原始数据。可以修改 `plot.py` 或 `view.json` 继续精修；首版不增加派生曲线运算或内置 TS 编辑器。

## 示例

- `packages/fly_ruler/plot/examples/comparison.ts`：多 source、多 batch 的 typed TS 比较视图示例，下载版本导入相邻 `plot-api.ts`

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
  -d '{"selections":[{"sourceId":"test_data.parquet","batch":0,"column":"y:position"}],"maxPoints":500}'
```

## 排障

| 现象 | 先查什么 |
| --- | --- |
| 看不到任何批次 | `--data-dir` 是否指向记录输出目录；文件是否为该目录或子目录中的 `.parquet` |
| source 搜索没有结果 | 检查输入是否匹配文件名、显示名、相对路径或其中任一列名；清空搜索查看完整列表 |
| 点变量没有反应 | 是否已经建图或选中图表；没有选中时面板会给出提示与建图按钮 |
| 变量列表为空 | 列名要写成 `category:path` 或 `category:path[index]`（如 `y:position`、`x:Root.plant::x[0]`）；没有 `:` 的列以及 `batch`、`step`、`time` 都不进入变量树 |
| 数据更新后界面没变 | Parquet 或 metadata 的变化会触发 `catalogChanged`，且有 300ms 去抖；写入完成后稍等或手动刷新目录 |
| 曲线点数比记录少 | 服务端按 `maxPoints` 降采样，省略时前后端都用默认值 1600 |
| 卡片显示“未关联模型” | 记录里是否有 `compiled_model.artifact_key`；产物是否在数据目录下的 `artifacts/` 里；必要时用 `--artifact` 指定产物根 |
| 端口显示“推断关联” | 产物清单里的校验和与 IR 不一致，或列名只对上了类别；检查产物是否被重新编译过 |
| 端口详情是空的 | 列名无法唯一对应端口，或该列是系统列；系统列与未匹配列不显示端口 |
| 脚本一直不返回 | 默认 60 秒超时后会标出超时；脚本本身耗时较长时用 `--script-timeout` 调大 |
| 脚本报权限错误 | 子进程只能读脚本目录、数据目录与临时目录；把辅助模块放到脚本同一目录，或让脚本只读数据目录内的文件 |
| 端口被占用 | 换 `--port`，默认 18000 |
| 工作区设置丢失 | 快照只存在平台缓存目录里；`fr-plot cache clear` 会一并清掉 |
| 元数据或模型信息没显示 | 确认同目录存在 `<stem>_metadata.json`，且文件名与 Parquet 的 stem 一致 |

## 相关页面

- [plot 实现](../../dev/components/plot.md)：架构、公开接口与扩展
- [plot 脚本 API](../../dev/components/plot-script-api.md)：脚本类型、视图契约与校验规则
- [记录与回读](../runtime/recording.md)：`Recorder.save()` 产出的文件
- [首个完整任务](../quickstart.md)：从仿真到浏览器出图
- [开发者手册](../../dev/index.md)：分层与验证入口
