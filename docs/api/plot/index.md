# Plot 脚本 API

> 本页由 `fr-docs gen-api` 从 Plot 共享 TypeScript 声明与 JSDoc 生成，请勿手工编辑；重新生成执行 `just api`。

脚本通过相邻的 `plot-api.ts` 导入类型，例如 `import type { PlotScript } from './plot-api.ts'`。获取文件及逐步建图见[脚本教程](../../guide/components/plot-scripting.md)，运行时默认值和校验规则见[契约与执行](../../dev/components/plot-script-api.md)。

字段是否可选以 TypeScript 声明为准；服务端 schema 的默认值不改变 TypeScript 的必填字段。以下包含脚本入口所引用的全部类型，不包含 GUI 内部状态。

## 公开声明

| 名称 | 说明 |
| --- | --- |
| [`PlotScript`](#plotscript) | 本地 TS 模块默认导出的函数；返回完整视图，成功校验后整体应用。 |
| [`PlotContext`](#plotcontext) | 外部脚本上下文；查询规则使用标准数组 filter 与完整列名。 |
| [`PlotSource`](#plotsource) | 已发现的 source 及完整结构；不包含降采样曲线。 |
| [`DataSourceSummary`](#datasourcesummary) | 数据源列表项，`id` 即相对 Parquet 路径。 |
| [`FileMetadata`](#filemetadata) | `<stem>_metadata.json` 的完整元数据。 |
| [`CompiledModelMeta`](#compiledmodelmeta) | 记录 Parquet 元数据里 `compiled_model` 字段的编译信息。 |
| [`FileStructure`](#filestructure) | 单个数据源的结构信息。 |
| [`VariableTree`](#variabletree) | 按 `category -> variable` 归类的变量树。 |
| [`VariableNode`](#variablenode) | 变量树节点；数组形式用于 `category:path[index]` 这类带下标的分量。 |
| [`PlotView`](#plotview) | GUI、脚本、快照与 Python 导出共享的完整视图。 |
| [`WorkspacePreferences`](#workspacepreferences) | 可持久化的界面偏好。 |
| [`ThemeMode`](#thememode) | 界面主题。取值与共享 UI 层 `@ui/utils/theme.ts` 的 `ThemeMode` 保持一致。 这里重复声明而不是从 `@ui` 再导出，是因为本目录会被复制进 Deno 编译产物 （见 `justfile` 的 `build`：`cp -R src/types "$RUNTIME/src/"`），而共享 UI 层 只在浏览器构建时参与打包，运行时不应依赖它。 |
| [`PlotRun`](#plotrun) | 可比较的轨迹。颜色和时间规则在所有面板共用。 |
| [`TimeTransform`](#timetransform) | 每条轨迹的时间变换；事件锚点使用原始时间（秒）。 |
| [`ChartModel`](#chartmodel) | 单张图表的模型。 |
| [`ChartCurveStyle`](#chartcurvestyle) | 图表上单条曲线的样式。 |
| [`CurveKey`](#curvekey) | 曲线唯一键，形如 `JSON [sourceId, batch, column]`。 |
| [`LinePattern`](#linepattern) | 折线样式。 |
| [`AxisSide`](#axisside) | 曲线挂在图表的左轴还是右轴。 |
| [`ChartViewState`](#chartviewstate) | 图表缩放状态，由 ECharts `dataZoom` 同步。 |
| [`DEFAULT_MAX_POINTS`](#default-max-points) | 曲线降采样的默认目标点数，前后端共享的数值契约。 服务端在 `POST /api/series/query` 省略 `maxPoints`（或 `POST /api/data` 省略 `max_points`）时回退到该值，前端工作区快照缺失该字段时同样回退到该值。 |

## `PlotScript`

本地 TS 模块默认导出的函数；返回完整视图，成功校验后整体应用。

```ts
export type PlotScript = (context: PlotContext) => PlotView | Promise<PlotView>;
```

## `PlotContext`

外部脚本上下文；查询规则使用标准数组 filter 与完整列名。

```ts
export interface PlotContext {
  dataDir: string;
  sources: PlotSource[];
}
```

| 字段 | 类型 | 可选 | 说明 |
| --- | --- | --- | --- |
| `dataDir` | `string` | 否 | 服务端解析后的数据目录绝对路径。 |
| `sources` | `PlotSource[]` | 否 | 可用 source 及完整批次/列结构，供 filter、find 等选择。 |

## `PlotSource`

已发现的 source 及完整结构；不包含降采样曲线。

```ts
export interface PlotSource extends DataSourceSummary {
  structure: FileStructure;
}
```

| 字段        | 类型            | 可选 | 说明 |
| ----------- | --------------- | ---- | ---- |
| `structure` | `FileStructure` | 否   | —    |

继承字段见 [`DataSourceSummary`](#datasourcesummary)；`Partial<T>` 将继承字段全部设为可选。

## `DataSourceSummary`

数据源列表项，`id` 即相对 Parquet 路径。

```ts
export interface DataSourceSummary {
  id: string;
  name: string;
  size: number;
  metadata?: FileMetadata;
}
```

| 字段 | 类型 | 可选 | 说明 |
| --- | --- | --- | --- |
| `id` | `string` | 否 | 数据源 id。 |
| `name` | `string` | 否 | 展示名，当前与 `id` 相同。 |
| `size` | `number` | 否 | 文件字节数。 |
| `metadata` | `FileMetadata` | 是 | 同名元数据文件内容，缺失时为 `undefined`。 |

## `FileMetadata`

`<stem>_metadata.json` 的完整元数据。

```ts
export interface FileMetadata {
  backend?: string;
  dt?: number;
  artifact_key?: string;
  target?: string;
  n_x?: number;
  n_u?: number;
  n_y?: number;
  execution_order?: string[];
  timestamp: string;
  total_records: number;
  save_timestamp: string;
  columns: string[];
  compiled_model?: CompiledModelMeta;
}
```

| 字段 | 类型 | 可选 | 说明 |
| --- | --- | --- | --- |
| `backend` | `string` | 是 | 后端名称。 |
| `dt` | `number` | 是 | 离散化步长（秒）。 |
| `artifact_key` | `string` | 是 | 编译产物的后端键。 |
| `target` | `string` | 是 | 记录声明的目标平台。 |
| `n_x` | `number` | 是 | 状态维数。 |
| `n_u` | `number` | 是 | 输入维数。 |
| `n_y` | `number` | 是 | 输出维数。 |
| `execution_order` | `string[]` | 是 | 执行的系统路径顺序。 |
| `timestamp` | `string` | 否 | 记录时间戳。 |
| `total_records` | `number` | 否 | 总记录数。 |
| `save_timestamp` | `string` | 否 | 保存时间戳。 |
| `columns` | `string[]` | 否 | 全部列名。 |
| `compiled_model` | `CompiledModelMeta` | 是 | 编译信息，字段缺失时的兼容来源。 |

## `CompiledModelMeta`

记录 Parquet 元数据里 `compiled_model` 字段的编译信息。

```ts
export interface CompiledModelMeta {
  backend?: string;
  dt?: number;
  artifact_key?: string;
  target?: string;
  n_x?: number;
  n_u?: number;
  n_y?: number;
  execution_order?: string[];
}
```

| 字段 | 类型 | 可选 | 说明 |
| --- | --- | --- | --- |
| `backend` | `string` | 是 | 后端名称，例如 `NumPyBackend`。 |
| `dt` | `number` | 是 | 离散化步长（秒）。 |
| `artifact_key` | `string` | 是 | 编译产物的后端键，用于在 `artifacts/` 下定位端口声明。 |
| `target` | `string` | 是 | 记录声明的目标平台；旧版记录没有该字段。 |
| `n_x` | `number` | 是 | 状态维数。 |
| `n_u` | `number` | 是 | 输入维数。 |
| `n_y` | `number` | 是 | 输出维数。 |
| `execution_order` | `string[]` | 是 | 执行的系统路径顺序。 |

## `FileStructure`

单个数据源的结构信息。

```ts
export interface FileStructure {
  batches: number[];
  time_range: {
    min: number;
    max: number;
  };
  batchStarts: Record<string, number>;
  variables: VariableTree;
  columns: string[];
}
```

| 字段 | 类型 | 可选 | 说明 |
| --- | --- | --- | --- |
| `batches` | `number[]` | 否 | 批次号列表。 |
| `time_range` | `{     min: number     max: number   }` | 否 | 时间范围（秒）。 |
| `batchStarts` | `Record<string, number>` | 否 | 每个 batch 完整数据的首个原始时间。 |
| `variables` | `VariableTree` | 否 | 变量树。 |
| `columns` | `string[]` | 否 | 原始列名列表。 |

## `VariableTree`

按 `category -> variable` 归类的变量树。

```ts
export interface VariableTree {
  [category: string]: {
    [varName: string]: VariableNode[] | VariableNode;
  };
}
```

| 字段 | 类型 | 可选 | 说明 |
| --- | --- | --- | --- |
| `category: string` | `{     [varName: string]: VariableNode[] \| VariableNode   }` | 按键 | 索引签名 |

## `VariableNode`

变量树节点；数组形式用于 `category:path[index]` 这类带下标的分量。

```ts
export interface VariableNode {
  path?: string;
  children?: VariableNode[];
  index?: string;
}
```

| 字段       | 类型             | 可选 | 说明                              |
| ---------- | ---------------- | ---- | --------------------------------- |
| `path`     | `string`         | 是   | 完整列名 `category:path[index]`。 |
| `children` | `VariableNode[]` | 是   | 子节点。                          |
| `index`    | `string`         | 是   | 下标片段，形如 `[0]`。            |

## `PlotView`

GUI、脚本、快照与 Python 导出共享的完整视图。

```ts
export interface PlotView extends Partial<WorkspacePreferences> {
  version: 1;
  runs: PlotRun[];
  charts: ChartModel[];
  syncCharts: boolean;
  maxPoints: number;
  missing: "warn" | "strict";
  artifactRoots?: Record<string, string>;
}
```

| 字段 | 类型 | 可选 | 说明 |
| --- | --- | --- | --- |
| `version` | `1` | 否 | 视图格式版本，必须显式提供字面量 1。 |
| `runs` | `PlotRun[]` | 否 | 参与视图的轨迹，不可重复 sourceId + batch。 |
| `charts` | `ChartModel[]` | 否 | 面板列表，每条曲线必须引用 runs 里的轨迹。 |
| `syncCharts` | `boolean` | 否 | 全局时间轴联动；各面板还可单独解除。 |
| `maxPoints` | `number` | 否 | 正整数显示降采样上限，不影响 Python 导出原始点数。 |
| `missing` | `'warn' \| 'strict'` | 否 | 缺失轨迹/变量时，warn 跳过并报告；strict 拒绝整个候选视图。 |
| `artifactRoots` | `Record<string, string>` | 是 | 每个数据源自定的产物根目录覆盖，键为数据源 id。 |

继承字段见 [`WorkspacePreferences`](#workspacepreferences)；`Partial<T>` 将继承字段全部设为可选。

## `WorkspacePreferences`

可持久化的界面偏好。

```ts
export interface WorkspacePreferences {
  theme: ThemeMode;
  leftPanelOpen: boolean;
  rightPanelOpen: boolean;
}
```

| 字段             | 类型        | 可选 | 说明                     |
| ---------------- | ----------- | ---- | ------------------------ |
| `theme`          | `ThemeMode` | 否   | 主题。                   |
| `leftPanelOpen`  | `boolean`   | 否   | 左侧数据源面板是否展开。 |
| `rightPanelOpen` | `boolean`   | 否   | 右侧检查器是否展开。     |

## `ThemeMode`

界面主题。取值与共享 UI 层 `@ui/utils/theme.ts` 的 `ThemeMode` 保持一致。

这里重复声明而不是从 `@ui` 再导出，是因为本目录会被复制进 Deno 编译产物（见 `justfile` 的 `build`：`cp -R src/types "$RUNTIME/src/"`），而共享 UI 层只在浏览器构建时参与打包，运行时不应依赖它。

```ts
export type ThemeMode = "light" | "dark";
```

## `PlotRun`

可比较的轨迹。颜色和时间规则在所有面板共用。

```ts
export interface PlotRun {
  sourceId: string;
  batch: number;
  name: string;
  color: string;
  time: TimeTransform;
}
```

| 字段 | 类型 | 可选 | 说明 |
| --- | --- | --- | --- |
| `sourceId` | `string` | 否 | 相对数据目录的 Parquet 路径，包含扩展名。 |
| `batch` | `number` | 否 | 文件里的整数批次号；与 sourceId 一起标识轨迹。 |
| `name` | `string` | 否 | 图例中使用的轨迹显示名称。 |
| `color` | `string` | 否 | #rrggbb 颜色；默认组织曲线时用于跨面板保持一致。 |
| `time` | `TimeTransform` | 否 | 此轨迹的显示时间变换，作用于所有面板。 |

## `TimeTransform`

每条轨迹的时间变换；事件锚点使用原始时间（秒）。

```ts
export type TimeTransform =
  | {
      origin: "raw";
      offset: number;
    }
  | {
      origin: "start";
      offset: number;
    }
  | {
      origin: "event";
      eventTime: number;
      offset: number;
    };
```

## `ChartModel`

单张图表的模型。

```ts
export interface ChartModel {
  id: string;
  title: string;
  x: number;
  y: number;
  w: number;
  h: number;
  curveStyles: ChartCurveStyle[];
  linked?: boolean;
  xLabel?: string;
  yLabel?: string;
  yMin?: number;
  yMax?: number;
  yRightLabel?: string;
  yRightMin?: number;
  yRightMax?: number;
  legend?: boolean;
  viewState?: ChartViewState;
}
```

| 字段 | 类型 | 可选 | 说明 |
| --- | --- | --- | --- |
| `id` | `string` | 否 | 图表唯一 id。 |
| `title` | `string` | 否 | 标题。 |
| `x` | `number` | 否 | 网格布局列坐标（单位：栅格）。 |
| `y` | `number` | 否 | 网格布局行坐标。 |
| `w` | `number` | 否 | 宽度（最小 4）。 |
| `h` | `number` | 否 | 高度（最小 4）。 |
| `curveStyles` | `ChartCurveStyle[]` | 否 | 曲线样式列表。 |
| `linked` | `boolean` | 是 | 是否参加时间轴联动；运行时缺省为 true。 |
| `xLabel` | `string` | 是 | 时间轴标题；运行时缺省为 time (s)。 |
| `yLabel` | `string` | 是 | 左侧数值轴标题。 |
| `yMin` | `number` | 是 | 左侧数值轴下限；省略则自动取值。 |
| `yMax` | `number` | 是 | 左侧数值轴上限；同时给出上下限时必须递增。 |
| `yRightLabel` | `string` | 是 | 右侧数值轴标题；仅存在右轴曲线时显示。 |
| `yRightMin` | `number` | 是 | 右侧数值轴下限；省略则自动取值。 |
| `yRightMax` | `number` | 是 | 右侧数值轴上限。 |
| `legend` | `boolean` | 是 | 是否显示图例；运行时缺省为 true。 |
| `viewState` | `ChartViewState` | 是 | 缩放状态。 |

## `ChartCurveStyle`

图表上单条曲线的样式。

```ts
export interface ChartCurveStyle {
  curveKey: CurveKey;
  alias: string;
  color: string;
  linePattern: LinePattern;
  lineWidth: number;
  visible: boolean;
  axis?: AxisSide;
}
```

| 字段 | 类型 | 可选 | 说明 |
| --- | --- | --- | --- |
| `curveKey` | `CurveKey` | 否 | 曲线唯一键。 |
| `alias` | `string` | 否 | 用户可编辑的别名。 |
| `color` | `string` | 否 | 十六进制颜色。 |
| `linePattern` | `LinePattern` | 否 | 折线样式。 |
| `lineWidth` | `number` | 否 | 线宽。 |
| `visible` | `boolean` | 否 | 是否可见。 |
| `axis` | `AxisSide` | 是 | 数值轴配置标记；当前渲染与 Python 导出仍为单轴，仅保存选择。 |

## `CurveKey`

曲线唯一键，形如 `JSON [sourceId, batch, column]`。

```ts
export type CurveKey = string;
```

## `LinePattern`

折线样式。

```ts
export type LinePattern = "solid" | "dashed" | "dotted";
```

## `AxisSide`

曲线挂在图表的左轴还是右轴。

```ts
export type AxisSide = "left" | "right";
```

## `ChartViewState`

图表缩放状态，由 ECharts `dataZoom` 同步。

```ts
export interface ChartViewState {
  zoomStartValue?: number | null;
  zoomEndValue?: number | null;
}
```

| 字段             | 类型             | 可选 | 说明             |
| ---------------- | ---------------- | ---- | ---------------- |
| `zoomStartValue` | `number \| null` | 是   | 数值轴缩放起点。 |
| `zoomEndValue`   | `number \| null` | 是   | 数值轴缩放终点。 |

## `DEFAULT_MAX_POINTS`

曲线降采样的默认目标点数，前后端共享的数值契约。

服务端在 `POST /api/series/query` 省略 `maxPoints`（或 `POST /api/data` 省略 `max_points`）时回退到该值，前端工作区快照缺失该字段时同样回退到该值。

```ts
export const DEFAULT_MAX_POINTS = 1600;
```
