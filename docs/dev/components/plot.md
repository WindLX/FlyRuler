# Plot 实现：数组快照、按需显示与呈现往返

Plot 的 Python 实现在 `fly_ruler_std.runtime.plot`，前端源码位于 `packages/fly_ruler/plot/src`，采用 Vue Composition API、Pinia 与 ECharts。使用方式见[用户手册](../../guide/components/plot.md)，架构取舍见[设计决策](../../adr/0001-plot-python-runtime.md)。

## 模块职责

- `model.py`：View、Panel、只读 float64 数组和 Pydantic 呈现配置。line 登记时复制数组，不受调用者后续修改影响；服务启动时冻结独立呈现和曲线映射。
- `data.py`：按原序取查看窗口、显示降采样和精确原始样本查询。
- `app.py`：快照描述、二进制显示数据和 Python 呈现导出三个领域路由。
- `server.py`：将 View 接入共用 `runtime._web`，提供 start/serve。
- `runtime._web`：Starlette 静态网页、健康检查以及 Uvicorn 的监听、线程、就绪、关闭和浏览器打开；Graph 与 Plot 均通过它运行，不共享领域数据。
- 前端 `axes.ts`：从元数据统一计算线性或对数横轴的数据域、显式范围和联动窗口，供图表与编辑动作共用。
- 前端 Pinia：每个标签页独立的呈现编辑与缩放范围；大曲线显示数组使用 shallowRef，不进行深层响应式代理。

## HTTP 与二进制契约

| 路由 | 用途 |
| --- | --- |
| `GET /api/health` | 返回 `{"status":"ok"}` |
| `GET /api/view` | 固定呈现、曲线点数与横轴范围（含正值范围），`version=1`、`encoding=float64-le-xy` |
| `GET /api/series?id=...&width=...&xmin=...&xmax=...` | 按登记曲线和显示范围获取 XY |
| `GET /api/series?id=...&exact=1&x=...&y=...` | 原始样本 index/x/y；y 可省略 |
| `POST /api/presentation/python` | 校验呈现引用并返回 Python 配置代码 |

显示响应是小端 float64 交错 `(x0,y0,x1,y1,...)`，每点 16 字节，非有限数据以 NaN 对表示断点。浏览器用 DataView 显式按小端解码；不依赖客户端原生字节序。width 在 1–8192 之间，xmin/xmax 可省略，显式范围必须有限且递增。不存在的曲线返回 404，无效请求返回 400；未知 API 或资源返回 404，不将缺失脚本当成首页。

服务启动时一次计算每条曲线的 `xmin`、`xmax` 和 `positive_xmin`、`positive_xmax`。正值边界只统计 x 大于零且 x/y 均有限的原始样本；不存在时为 null。对数横轴使用正值边界构造轴域与 dataZoom 窗口，不把零或负数传给对数缩放，也不从降采样结果推测原始边界。显式对数横轴边界须大于零；无正值数据或无正值联动窗口时显示提示。

接口只接受已登记标识，不读取客户端指定的路径、SQL 或列名。降采样与精确查询在线程池执行，保留网页生命周期的响应能力。

## 降采样依据与精确读取

先在原始序列中筛选查看窗口。对于横轴非单调的 XY，还保留横跨窗口的相邻线段端点，避免只有端点均在窗口外的线段消失。各片段间插入断点，不按 x 或 time 排序。

当可见样本数量不超过像素宽度的六倍时，返回该部分原始样本。更大时按原始样本索引分桶，每桶保留首尾与 x/y 最小、最大值所在样本，取索引并集后按原序输出。桶内最多贡献六个样本，断点和片段边缘另行保留；因此 width 是显示分辨率预算而非绝对点数上限。此方法保留极值，防止等间隔抽点漏掉窄尖峰；不保证缩略图保留每个局部细节，放大后重新请求原始分辨率。

精确查询从完整有限原始样本中选择最近点：仅传 x 时比较横轴距离，传 x/y 时比较当前坐标数值的欧氏距离；返回原始索引，不插值。数组保留 float64，因此十进制界面显示与二进制数值具有相应的浮点表示限制。

## 呈现与 Record 的契约

Presentation 不含数据。曲线身份独立于面板和标签；面板与曲线归属必须唯一，应用缺失引用时在修改 View 前失败。新数据中未被配置引用的曲线保留。Python 代码通过构造器与转义后的字面量输出，不执行客户端代码。

Recorder 的 get_dataframe 复用保存 Parquet 的 columnar_data 布局；Loader 无模型时允许按完整列读取，模型辅助路径操作仍需要 model。Plot 不自行解析模型形状，不自动连接不同 batch。

## 构建与验证入口

前端 `just build` 通过 `scripts/prepare_web.py plot` 准备包内 `_static`；Graph 使用同一个资源准备器。build_backend 在 wheel/sdist 构建前检查两套资源，sdist 自带网页，从发布源码包构建不需要 Node。Plot 无 CLI、Deno、数据库、脚本编辑器、文件监听或独立二进制发行。

先运行 Plot 的 `just check`、`just test`、`just test-browser`，Python 窄回归位于 `tests/std/runtime/plot`，共享提取同时覆盖 `tests/std/runtime/graph`。发行验收检查两套网页并在干净安装环境启动服务；完整入口以根和包内 justfile 为准。
