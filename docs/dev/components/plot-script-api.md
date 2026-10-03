# plot 脚本 API：类型契约与视图校验

plot 的外部 TS 脚本、工作区快照与 Python 导出共用同一份视图契约：脚本返回的 `PlotView`、快照文件里的 JSON 与服务端校验和解析用的是同一套 schema，因此脚本能表达的东西与 GUI 能保存的东西完全一致。事实源有三处，改动时同步维护：

- `packages/fly_ruler/plot/src/types/index.ts`：对外类型，`GET /api/script/types` 原样投递成 `plot-api.ts` 供外部编辑器使用。
- `packages/fly_ruler/plot/src/types/view.ts`：zod schema 与跨字段校验，脚本结果、快照都走 `parsePlotView`。
- `packages/fly_ruler/plot/server/schema.ts`：HTTP 边界的请求与响应镜像，请求体校验失败统一返回 400。

## 脚本入口

脚本是一个本地 TS 模块，默认导出一个函数，接收 `PlotContext`，返回 `PlotView` 或它的 Promise：

```ts
export type PlotScript = (context: PlotContext) => PlotView | Promise<PlotView>;
```

| 上下文字段 | 类型           | 说明                                       |
| ---------- | -------------- | ------------------------------------------ |
| `dataDir`  | `string`       | 服务启动时的数据目录绝对路径               |
| `sources`  | `PlotSource[]` | 已发现的记录文件及完整结构，不含降采样曲线 |

`PlotSource` 在数据源摘要之外带上列结构：

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `id` | `string` | 相对数据目录的路径，含扩展名，例如 `experiment-a/run.parquet` |
| `name` | `string` | 展示名，当前与 `id` 相同 |
| `size` | `number` | 文件字节数 |
| `metadata` | `FileMetadata \| undefined` | 同名 `<stem>_metadata.json` 的内容 |
| `structure.batches` | `number[]` | 批次号列表 |
| `structure.time_range` | `{ min: number; max: number }` | 完整数据的时间范围（秒） |
| `structure.batchStarts` | `Record<string, number>` | 每个 batch 完整数据的首个原始时间 |
| `structure.variables` | `VariableTree` | 按 `category -> variable` 归类的变量树 |
| `structure.columns` | `string[]` | 原始列名 |

选择数据用标准的数组方法，匹配的是 `id` 或完整列名：

```ts
const picked = context.sources.filter((source) =>
  source.id.endsWith("run.parquet"),
);
const hasPosition = context.sources.some((source) =>
  source.structure.columns.includes("y:position"),
);
```

## 执行模型

`POST /api/script/run` 与 `fr-plot serve --script <path>` 走同一套执行服务（`packages/fly_ruler/plot/server/script.ts`）：

1. 先用外部 Deno 做 `deno check --no-config --no-lock --no-remote --no-npm <path>`，类型不通过就不执行。
2. 再用新子进程 `deno run` 同标志执行，模块图允许相邻本地辅助模块；首版不解析远程模块与 npm 包。
3. 脚本的子进程权限只有 `--allow-read=<脚本目录>,<数据目录>,<临时目录>` 与 `--allow-write=<结果文件>`，没有网络、子进程、环境变量与 FFI。
4. 结果通过临时目录里的 JSON 文件取回，脚本自己的 `console` 输出不会污染结果；临时目录在结束时清理。
5. 单次运行默认 60 秒超时，`--script-timeout <ms>` 可以覆盖；超时后杀掉子进程，响应里 `timeout: true` 且 `exitCode` 为 137。
6. 响应形如 `{ result, stdout, stderr, exitCode, durationMs, timeout }`，`stdout` 与 `stderr` 各截断到 4096 字节后原样回传，便于在界面上排查。
7. 类型、语法、执行或配置失败时保留原视图并显示错误；PATH 中没有 Deno 时，启动脚本状态带 `error`，运行请求返回同样的说明。

`result` 是 `{ view, warnings }`：`view` 已经过 `parsePlotView` 校验，`warnings` 记录解析阶段丢弃或推断的引用。

## 视图契约

`PlotView` 是脚本、快照的共同载荷：

| 字段 | 类型 | 必填 | 默认值 | 说明 |
| --- | --- | --- | --- | --- |
| `version` | `1` | 是 | 无 | 版本必须显式写出，只接受字面量 `1` |
| `runs` | `PlotRun[]` | 是 | 无 | 参与比较的轨迹，颜色与时间规则在全部面板共用 |
| `charts` | `ChartModel[]` | 是 | 无 | 面板与曲线样式 |
| `syncCharts` | `boolean` | 否 | `true` | 是否联动时间轴 |
| `maxPoints` | `number` | 否 | `1600` | 显示降采样上限，取值来自 `DEFAULT_MAX_POINTS` |
| `missing` | `'warn' \| 'strict'` | 否 | `'warn'` | 缺失引用的处理方式 |
| `theme` | `'light' \| 'dark'` | 否 | 无 | 界面主题，缺省沿用当前会话 |
| `leftPanelOpen` | `boolean` | 否 | 无 | 左侧数据源面板是否展开 |
| `rightPanelOpen` | `boolean` | 否 | 无 | 右侧检查器是否展开 |
| `artifactRoots` | `Record<string, string>` | 否 | 无 | 按数据源 id 覆盖编译产物根目录 |

`PlotRun`：

| 字段       | 类型            | 说明                             |
| ---------- | --------------- | -------------------------------- |
| `sourceId` | `string`        | 非空，取自 `structure` 里的 `id` |
| `batch`    | `number`        | 整数批次号                       |
| `name`     | `string`        | 图例与检查器里显示的名字         |
| `color`    | `string`        | `#rrggbb`                        |
| `time`     | `TimeTransform` | 该轨迹的时间变换                 |

`TimeTransform` 是按 `origin` 区分的联合类型，显示时间统一为 `t_display = t_raw - anchor + offset`：

| 取值 | 字段 | 锚点 |
| --- | --- | --- |
| `{ origin: 'raw', offset }` | `offset: number` | 锚点为 0，保留原始时间 |
| `{ origin: 'start', offset }` | `offset: number` | 锚点为该 batch 完整数据的 `min(time)` |
| `{ origin: 'event', eventTime, offset }` | `eventTime: number`、`offset: number` | 锚点为脚本显式给出的原始时刻 |

`ChartModel`：

| 字段 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| `id` | `string` | 无 | 非空且全视图唯一 |
| `title` | `string` | 无 | 面板标题 |
| `x`、`y` | `number` | 无 | 栅格坐标，非负整数 |
| `w` | `number` | 无 | 宽度，4 到 12，且 `x + w <= 12` |
| `h` | `number` | 无 | 高度，最小 4 |
| `linked` | `boolean` | `true` | 该面板是否参与时间轴联动 |
| `xLabel` | `string` | `'time (s)'` | 横轴标题 |
| `yLabel` | `string` | `''` | 纵轴标题 |
| `yMin`、`yMax` | `number` | 无 | 有限数，都给出时必须 `yMin < yMax` |
| `legend` | `boolean` | `true` | 是否显示图例 |
| `curveStyles` | `ChartCurveStyle[]` | 无 | 该面板的曲线 |
| `viewState` | `{ zoomStartValue?, zoomEndValue? }` | 无 | 数值轴缩放范围，都给出时必须递增 |

`ChartCurveStyle`：

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `curveKey` | `string` | 曲线键，见下节；同一面板内唯一 |
| `alias` | `string` | 用户可编辑的别名，图例优先显示它 |
| `color` | `string` | `#rrggbb` |
| `linePattern` | `'solid' \| 'dashed' \| 'dotted'` | 折线样式 |
| `lineWidth` | `number` | 正的有限数 |
| `visible` | `boolean` | 是否绘制 |
| `axis` | `'left' \| 'right'` | 可选的保存标记；当前浏览器渲染和 Python 导出仍为单轴 |

## 曲线键

曲线键是三个字段组成的 JSON 数组，用 `JSON.stringify([sourceId, batch, column])` 生成，例如 `["experiment-a/run.parquet",0,"y:position"]`。用 JSON 而不是 `:`、`/` 之类的分隔符，是为了让路径与列名里的任意字符都不产生歧义；`decodeCurveKey` 用 tuple schema 解析回 `{ sourceId, batch, column }`。

列名保持记录侧契约 `category:path[index]`，`batch`、`step`、`time` 三个系统列不进入变量树，也不能作为曲线列。列的语义与端口对应关系见[记录与回读](../../guide/runtime/recording.md)。

## 校验与解析

`parsePlotView` 先做 schema 校验（补齐默认值），再做跨字段校验，任一失败都会抛错并阻止视图生效：

| 校验 | 失败信息 |
| --- | --- |
| `version` 不是 1 | zod 报错，指出字面量不匹配 |
| 轨迹 `(sourceId, batch)` 重复 | `Duplicate trajectory: ["...",0]` |
| 面板 id 重复 | `Duplicate panel: <id>` |
| 面板超出 12 列栅格 | `Panel outside grid: <id>` |
| 同时给出上下限且 `yMin >= yMax` | `Invalid y range: <id>` |
| 缩放范围 `zoomStartValue >= zoomEndValue` | `Invalid time range: <id>` |
| 同一面板内曲线键重复 | `Duplicate curve: <curveKey>` |
| 曲线所属轨迹不在 `runs` 里 | `Curve has no trajectory: <curveKey>` |

通过校验后还要按当前数据目录解析引用：`POST /api/view/resolve` 与 GUI 的 `usePlotView` 共用 `packages/fly_ruler/plot/server/view.ts`，把 `runs` 和 `curveStyles` 与真实存在的文件、批次、列名对齐。`missing: 'warn'` 时丢弃缺失引用并把原因写进 `warnings`，界面照常显示其余曲线；`missing: 'strict'` 时整份候选视图被拒绝，当前视图保持不变。解析只丢弃引用，不会改写脚本给出的视图内容。

脚本视图与快照的一个区别是轨迹的完整性：视图里每条 `curveStyles` 都必须有对应的 `runs` 条目，所以先加曲线再补轨迹的写法无法通过校验；用 `runs` 描述比较对象、用 `charts` 描述它们画在哪，是最省事的顺序。

## 获取类型声明

推荐执行 `fr-plot script init <目录>`，从当前二进制离线导出 `plot-api.ts`、`comparison.ts` 与 `deno.json`；已有同名文件则报错，不覆盖用户脚本。HTTP 下载复用 `server/script_assets.ts` 的同一资源读取接口。安装器只安装可执行文件，类型资源嵌入其中，未注册成 npm 包。

| 端点 | 返回 |
| --- | --- |
| `GET /api/script/types` | `plot-api.ts`，即 `src/types/index.ts` 原文 |
| `GET /api/script/example` | `comparison.ts`，多 source、多 batch 的示例，导入相邻的 `plot-api.ts` |

初始化后通过 `--script` 关联入口，再在网页编辑器或外部编辑器修改；GUI 重跑使用同一个执行服务。类型声明只包含契约本身，不含 Deno 或浏览器 API。

## 相关页面

- [脚本绘图教程](../../guide/components/plot-scripting.md)：从离线初始化到批量比较和时间对齐
- [自动生成 API 参考](../../api/plot/)：TypeScript 签名、字段和 JSDoc，由 `just api` 生成并参与漂移校验

- [plot 组件](../../guide/components/plot.md)：安装、使用范式与排障
- [plot 实现](plot.md)：服务端文件分工、HTTP 端点与产物关联
- [记录与回读](../../guide/runtime/recording.md)：Parquet 与元数据的产物结构与列名规则

## 右侧纵轴

图表的 `yRightLabel`、`yRightMin` 和 `yRightMax` 分别定义右侧纵轴标题及数值范围。曲线的 `axis: 'right'` 指向右轴，缺省或 `'left'` 使用左轴。右轴仅在存在可见右轴曲线时显示；两侧范围分别校验，GUI、快照、脚本和 Python 导出使用同一规则。
