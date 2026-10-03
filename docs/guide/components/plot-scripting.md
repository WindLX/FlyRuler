# Plot 脚本绘图：从第一条曲线到多次仿真比较

脚本适合把经常重复的运行选择、曲线组合、布局和样式保存成可编辑的 TypeScript 文件。Plot 给脚本一份当前数据目录的清单，脚本返回完整视图；GUI、快照和 Matplotlib 导出使用同一份配置。这个章节从获取接口文件开始，逐步写出一条曲线、批量比较和时间对齐。界面操作见 [Plot 用户手册](plot.md)，全部签名与字段见 [Plot 脚本 API 参考](../../api/plot/)。

## 1. 建立脚本目录并获得接口文件

已安装 `fr-plot` 后，在准备保存分析脚本的目录执行：

```bash
fr-plot script init analysis
```

命令不启动 Web 服务，不需要前端、后端或外部 Deno，也不访问网络。它从当前二进制里取出类型与示例，生成三个文件：

```text
analysis/
├── plot-api.ts       与当前 fr-plot 一同构建的类型契约
├── comparison.ts     可修改的多 source、多 batch 绘图示例
└── deno.json         提供 deno task check 的本地配置
```

任何同名文件已存在都会报错，不覆盖现有脚本。可以指定新目录，也可以在不含这三个文件的现有目录中初始化。

`plot-api.ts` 的源码是 `packages/fly_ruler/plot/src/types/index.ts`。构建 `fr-plot` 时它被嵌入可执行文件；安装器安装的是二进制，没有另装一个 npm 包，也不会自动把这个 TS 文件放在项目旁。初始化命令把嵌入内容导出到用户指定目录，用户脚本从相邻文件导入：

```ts
import type { PlotScript } from "./plot-api.ts";
```

`import type` 只参与类型检查。脚本可以使用编辑器的补全、跳转与错误提示，不需要导入 Plot 的 Pinia store、DOM 或 ECharts 对象，也不需要知道安装程序的内部解压路径。

已经启动服务时，也可以在右侧检查器的“脚本”分区下载类型声明和示例，或从后端下载到同一目录：

```bash
curl -fsS http://127.0.0.1:18000/api/script/types -o analysis/plot-api.ts
curl -fsS http://127.0.0.1:18000/api/script/example -o analysis/comparison.ts
```

这两个下载地址属于后端；前端 Vite 端口可能不同。离线初始化和 HTTP 下载共用同一份嵌入资源。

## 网页中编辑关联脚本

左侧活动栏的“脚本”打开底部面板，拖动上边缘调整高度，最大化按钮扩大编辑空间。Monaco 提供 TypeScript 高亮、搜索、撤销和 Plot API 类型提示；编辑器及语言 worker 随 fr-plot 打包，离线可用。`plot-api.ts` 只读。浏览器的提示用于辅助编辑，执行前仍由服务端 Deno 检查。

“保存”或 Ctrl/Cmd+S 写回当前页签的文件，不执行脚本。“重跑”执行磁盘上的入口；“保存并重跑”先保存所有修改过的模块，全部成功后再执行。代码草稿和运行日志在关闭面板、切换图表后保留。脚本失败保留当前图表。

外部修改会通过监听通知网页：没有草稿时自动载入新内容，有草稿时保留草稿并提示冲突。可比较差异、重新载入磁盘版本，或明确覆盖已看到的磁盘版本；再次发生修改仍会拒绝覆盖。文件变化只提示，不自动执行脚本。

## 2. 先运行自带示例

检查和执行脚本需要 PATH 中有 Deno 2.x。先检查初始化生成的示例，再指定真实记录目录运行：

```bash
cd analysis
deno task check
fr-plot serve --data-dir ../results --script comparison.ts
```

浏览器打开服务打印的地址，默认是 `http://127.0.0.1:18000`。示例比较所有已发现文件的各个 batch，每个 `y:` 变量使用一个面板；同一面板里叠加不同运行的曲线。如果数据没有 `y:` 列，示例不会自动猜测其他变量，可以按后面的步骤选择实际列名。

`--data-dir` 与 `--script` 的相对路径都按启动命令所在目录解析。CLI 关联服务器本地脚本文件。点击左侧活动栏“脚本”打开底部编辑器，入口和本地辅助模块使用多文件页签；也可在外部编辑器修改。保存后点击重跑应用视图。

## 3. 理解输入和输出

脚本默认导出一个 `PlotScript` 函数。输入 `context` 是 `PlotContext`，包含数据根目录绝对路径和 `sources` 数组。Plot 已经读取各文件的结构，脚本通过普通数组查询选择数据，无需自己打开 Parquet：

| 查询对象 | 用途 |
| --- | --- |
| `source.id` | 相对数据目录的文件路径，包含 `.parquet`，如 `experiment-a/run.parquet` |
| `source.structure.batches` | 文件中实际存在的 batch 号，不保证从 0 开始或连续 |
| `source.structure.columns` | 完整原始列名，如 `y:position`、`x:Root.plant::state[0]` |
| `source.structure.batchStarts` | 每个 batch 完整数据的起始时间，以批次号字符串为键 |
| `source.metadata` | 可选的现有记录元数据，如后端、步长和产物键 |

一个 source 是一个文件，一个 run 是“文件相对路径＋batch”的轨迹。返回的 `PlotView` 用 `runs` 声明参与比较的轨迹，用 `charts` 声明图表以及放进图表的曲线。每条曲线必须属于 `runs` 中的一条轨迹。

## 4. 自己写第一条曲线

用下面的完整内容替换 `comparison.ts`。它选择第一个有 batch 的文件、该文件的第一个 batch 和第一个 `y:` 输出变量：

```ts
import type { PlotScript } from "./plot-api.ts";

const createView: PlotScript = (context) => {
  const source = context.sources.find(
    (item) => item.structure.batches.length > 0,
  );
  if (!source) throw new Error("数据目录中没有可绘制的运行");
  const batch = source.structure.batches[0]!;
  const column = source.structure.columns.find((name) => name.startsWith("y:"));
  if (!column) throw new Error(`没有 y: 输出变量：${source.id}`);

  const run = {
    sourceId: source.id,
    batch,
    name: `${source.name} [${batch}]`,
    color: "#38BDF8",
    time: { origin: "raw" as const, offset: 0 },
  };

  return {
    version: 1,
    runs: [run],
    syncCharts: true,
    maxPoints: 1600,
    missing: "warn",
    charts: [
      {
        id: "output",
        title: column,
        x: 0,
        y: 0,
        w: 12,
        h: 4,
        xLabel: "time (s)",
        yLabel: column,
        legend: true,
        curveStyles: [
          {
            curveKey: JSON.stringify([source.id, batch, column]),
            alias: run.name,
            color: run.color,
            linePattern: "solid",
            lineWidth: 2,
            visible: true,
          },
        ],
      },
    ],
  };
};

export default createView;
```

再次执行 `deno task check`，再从 GUI 重跑或重新启动 `fr-plot serve --script comparison.ts`。预期得到一个面板、一条曲线，保留记录原始时间。这里的列选择可以改成 `columns.find((name) => name === 'y:position')`；完整列名必须和当前文件一致，三个系统列 `batch`、`step`、`time` 不能作为曲线列。

曲线键使用 `JSON.stringify([sourceId, batch, column])`，不要手工拼接分隔符。路径和变量名本来就可能包含 `:`、`::`、`/` 和数组下标，JSON 元组能保留它们的边界。

## 5. 比较多个文件和多个 batch

下面是另一个完整 `comparison.ts`。它挑选 `experiment-a/` 和 `experiment-b/` 下的结果，在两个面板中分别比较 `y:position` 与 `y:velocity`。将目录与列名改成自己的实验命名；找不到指定目录时明确报错，防止误以为已经比较了其他数据。

```ts
import type { PlotScript } from "./plot-api.ts";

const createView: PlotScript = (context) => {
  const sources = context.sources.filter(
    (source) =>
      source.id.startsWith("experiment-a/") ||
      source.id.startsWith("experiment-b/"),
  );
  if (!sources.length) throw new Error("没有找到指定实验目录的记录");
  const palette = ["#38BDF8", "#22C55E", "#F59E0B", "#A78BFA"];
  const trajectories = sources.flatMap((source) =>
    source.structure.batches.map((batch) => ({ source, batch })),
  );
  const runs = trajectories.map(({ source, batch }, index) => ({
    sourceId: source.id,
    batch,
    name: `${source.name} [${batch}]`,
    color: palette[index % palette.length]!,
    time: { origin: "raw" as const, offset: 0 },
  }));
  const columns = ["y:position", "y:velocity"];

  return {
    version: 1,
    runs,
    syncCharts: true,
    maxPoints: 1600,
    missing: "warn",
    charts: columns.map((column, index) => ({
      id: `panel-${index}`,
      title: column,
      x: 0,
      y: index * 4,
      w: 12,
      h: 4,
      linked: true,
      xLabel: "time (s)",
      yLabel: column,
      legend: true,
      curveStyles: runs.map((run) => ({
        curveKey: JSON.stringify([run.sourceId, run.batch, column]),
        alias: run.name,
        color: run.color,
        linePattern: "solid" as const,
        lineWidth: 2,
        visible: true,
      })),
    })),
  };
};

export default createView;
```

每条轨迹的颜色在两个面板中相同。网格有 12 列：`x/y` 是非负整数坐标，`w` 为 4～12，`h` 至少为 4，且 `x + w <= 12`。用 `x: 0, w: 6` 与 `x: 6, w: 6` 可以在同一行放两张图；面板 `id` 在全视图中必须唯一。

`missing: 'warn'` 会跳过实际不存在的轨迹或变量，并在界面列出警告；将它改为 `'strict'`，任何缺失都会拒绝整份候选视图并保留原视图。需要精确选择少数运行时，用 `source.id === 'experiment-a/run.parquet'` 和实际 batch 号筛选即可。

## 6. 调整时间、轴和样式

时间变换由各 run 的 `time` 字段控制，统一为“显示时间 = 原始时间 − 锚点 + 偏移”：

| 配置 | 效果 |
| --- | --- |
| `{ origin: 'raw', offset: 0 }` | 保留原始记录时间 |
| `{ origin: 'start', offset: 0 }` | 每个 batch 按完整数据起始时间归零 |
| `{ origin: 'raw', offset: 2 }` | 所有时间增加 2 秒 |
| `{ origin: 'event', eventTime: 12.5, offset: 0 }` | 把给定原始事件时刻 12.5 秒移到零 |

不同轨迹可给不同的 `eventTime`，用于对齐各次仿真的已知事件。脚本不自动检测阈值事件，首版也不计算派生曲线、滤波或差值。

面板可设置 `viewState: { zoomStartValue: 0, zoomEndValue: 10 }` 固定显示时间范围，`yMin/yMax` 固定左轴范围；这只改变显示，不裁剪 Python 导出的原始点列。`linked: false` 让单个面板退出时间轴联动，纵轴始终独立。曲线的 `linePattern` 支持 `solid/dashed/dotted`，`lineWidth` 必须为正数，`visible: false` 隐藏曲线，`axis` 的 `left/right` 标记可以保存到配置，但当前浏览器渲染与 Python 导出仍使用单个纵轴，它不会生成双轴图。

## 7. 拆分本地模块、重跑和导出

重复使用的颜色和名称可以放进相邻 `style.ts`：

```ts
export const palette = ["#38BDF8", "#22C55E", "#F59E0B"];
```

在脚本里用 `import { palette } from './style.ts'` 替代内置配色数组。每次重跑都重新类型检查，并在新的 Deno 子进程里加载本地模块图，保存辅助模块后重跑即可生效。执行器不加载远程或 npm 模块，也不自动读入用户的 Deno 配置；`deno.json` 的检查任务使用与执行器相同的模块限制。

脚本默认导出的函数也可以是 `async` 函数，只要最后返回完整 `PlotView`。类型检查、执行、超时或视图校验失败都会保留当前视图；右侧脚本分区显示退出码、耗时、stdout/stderr。`console.log` 可以检查选中的路径或列名，输出有长度上限。默认超时及可配置项见[契约与执行](../../dev/components/plot-script-api.md#执行模型)。

成功应用后，GUI 可以继续修改面板与曲线，这些属性修改不会回写原 TS。网页代码编辑器的保存会写回原脚本。重新运行脚本会重建脚本定义的视图；想保留当前 GUI 修改就另存 JSON 快照。新增记录只刷新目录，不自动重跑脚本。

最后在“导出”分区导出 Matplotlib Python。代码读取完整原始 Parquet，复现当前布局、样式、轴范围与显式时间变换；需要搬迁时勾选携带原始数据。具体命令见[Python 导出](plot.md#matplotlib-python-导出)。

## 8. 升级后的类型同步

接口文件与生成它的 `fr-plot` 构建对应。升级工具后，先在一个新目录执行 `fr-plot script init analysis-new`，保留自己的脚本，再将新 `plot-api.ts` 用于旧脚本目录并重新检查。不要用新示例覆盖已经修改的 `comparison.ts`。类型检查通过后再运行；服务端仍会校验候选视图及当前数据引用。

## 本章用到的 API

- [PlotScript、PlotContext](../../api/plot/#plotscript)：默认导出入口与可用数据清单。
- [PlotView](../../api/plot/#plotview)：完整视图、缺失模式与显示配置。
- [PlotRun、TimeTransform](../../api/plot/#plotrun)：轨迹身份、名称、颜色与时间锚点。
- [ChartModel、ChartCurveStyle](../../api/plot/#chartmodel)：布局、轴、曲线键及样式。
- [契约与校验](../../dev/components/plot-script-api.md)：运行时默认值、限制与执行结果。
