/**
 * Studio 绘图共享类型：定义数据源、变量树、曲线和绘图页的对外契约，
 * 与 Parquet 列名契约 `category:path[index]`（系统列 `batch`/`step`/`time` 除外）保持一致。
 */

/**
 * 曲线降采样的默认目标点数，前后端共享的数值契约。
 *
 * 服务端在 `POST /api/series/query` 省略 `maxPoints`（或 `POST /api/data` 省略
 * `max_points`）时回退到该值，前端工作区快照缺失该字段时同样回退到该值。
 */
export const DEFAULT_MAX_POINTS = 1600

/**
 * 界面主题。取值与共享 UI 层 `@ui/utils/theme.ts` 的 `ThemeMode` 保持一致。
 *
 * 这里重复声明而不是从 `@ui` 再导出，是因为本目录会被复制进 Deno 编译产物
 * （见 `justfile` 的 `build`：`cp -R src/types "$RUNTIME/src/"`），而共享 UI 层
 * 只在浏览器构建时参与打包，运行时不应依赖它。
 */
export type ThemeMode = 'light' | 'dark'
/** 折线样式。 */
export type LinePattern = 'solid' | 'dashed' | 'dotted'
/** 曲线挂在图表的左轴还是右轴。 */
export type AxisSide = 'left' | 'right'
/** 曲线唯一键，形如 `JSON [sourceId, batch, column]`。 */
export type CurveKey = string

/** 记录 Parquet 元数据里 `compiled_model` 字段的编译信息。 */
export interface CompiledModelMeta {
  /** 后端名称，例如 `NumPyBackend`。 */
  backend?: string
  /** 离散化步长（秒）。 */
  dt?: number
  /** 编译产物的后端键，用于在 `artifacts/` 下定位端口声明。 */
  artifact_key?: string
  /** 记录声明的目标平台；旧版记录没有该字段。 */
  target?: string
  /** 状态维数。 */
  n_x?: number
  /** 输入维数。 */
  n_u?: number
  /** 输出维数。 */
  n_y?: number
  /** 执行的系统路径顺序。 */
  execution_order?: string[]
}

/** `<stem>_metadata.json` 的完整元数据。 */
export interface FileMetadata {
  /** 后端名称。 */
  backend?: string
  /** 离散化步长（秒）。 */
  dt?: number
  /** 编译产物的后端键。 */
  artifact_key?: string
  /** 记录声明的目标平台。 */
  target?: string
  /** 状态维数。 */
  n_x?: number
  /** 输入维数。 */
  n_u?: number
  /** 输出维数。 */
  n_y?: number
  /** 执行的系统路径顺序。 */
  execution_order?: string[]
  /** 记录时间戳。 */
  timestamp: string
  /** 总记录数。 */
  total_records: number
  /** 保存时间戳。 */
  save_timestamp: string
  /** 全部列名。 */
  columns: string[]
  /** 编译信息，字段缺失时的兼容来源。 */
  compiled_model?: CompiledModelMeta
}

/** 数据源列表项；id 是稳定资源身份，relativePath 用于按位置筛选。 */
export interface DataSourceSummary {
  /** 所属资源根；脚本按相对路径筛选，id 用于引用。 */
  rootId?: string
  relativePath?: string
  path?: string
  /** 数据源 id。 */
  id: string
  /** 文件展示名，与内部资源身份分开。 */
  name: string
  /** 文件字节数。 */
  size: number
  /** 同名元数据文件内容，缺失时为 `undefined`。 */
  metadata?: FileMetadata
}

/** 变量树节点；数组形式用于 `category:path[index]` 这类带下标的分量。 */
export interface VariableNode {
  /** 完整列名 `category:path[index]`。 */
  path?: string
  /** 子节点。 */
  children?: VariableNode[]
  /** 下标片段，形如 `[0]`。 */
  index?: string
}

/** 按 `category -> variable` 归类的变量树。 */
export interface VariableTree {
  [category: string]: {
    [varName: string]: VariableNode[] | VariableNode
  }
}

/** 单个数据源的结构信息。 */
export interface FileStructure {
  /** 批次号列表。 */
  batches: number[]
  /** 时间范围（秒）。 */
  time_range: {
    min: number
    max: number
  }
  /** 每个 batch 完整数据的首个原始时间。 */
  batchStarts: Record<string, number>
  /** 变量树。 */
  variables: VariableTree
  /** 原始列名列表。 */
  columns: string[]
}

/** 已加载的数据源，包含摘要与结构。 */
export interface LoadedSource {
  summary: DataSourceSummary
  structure: FileStructure
}

/** 曲线引用，图表样式基于它。 */
export interface CurveRef {
  /** 曲线唯一键。 */
  key: CurveKey
  /** 数据源 id。 */
  sourceId: string
  /** 批次号。 */
  batch: number
  /** 列名。 */
  column: string
  /** 未重命名前的默认标签。 */
  defaultLabel: string
}

/** 单条曲线的统计量。 */
export interface CurveStats {
  /** 最小值。 */
  min: number
  /** 最大值。 */
  max: number
  /** 末值。 */
  last: number
  /** 起始时间（秒）。 */
  start: number
  /** 结束时间（秒）。 */
  end: number
}

/** 单条曲线的完整数据。 */
export interface CurveData {
  /** 曲线唯一键。 */
  key: CurveKey
  /** 数据源 id。 */
  sourceId: string
  /** 批次号。 */
  batch: number
  /** 列名。 */
  column: string
  /** `[time, value]` 点列。 */
  points: Array<[number, number]>
  /** 统计量，无有效点时缺省。 */
  stats?: CurveStats
}

/** `POST /api/series/query` 中的单条曲线选择。 */
export interface CurveSelection {
  /** 数据源 id。 */
  sourceId: string
  /** 批次号。 */
  batch: number
  /** 列名。 */
  column: string
}

/** `POST /api/series/query` 的请求体。 */
export interface SeriesQueryRequest {
  /** 曲线选择列表。 */
  selections: CurveSelection[]
  /** 可选时间窗（秒）。 */
  timeRange?: {
    start: number
    end: number
  }
  /** 降采样上限，省略时服务端按默认值处理。 */
  maxPoints?: number
}

/** `POST /api/series/query` 的响应体。 */
export interface SeriesQueryResponse {
  /** 曲线数据列表。 */
  series: CurveData[]
}

/** 图表上单条曲线的样式。 */
export interface ChartCurveStyle {
  /** 曲线唯一键。 */
  curveKey: CurveKey
  /** 用户可编辑的别名。 */
  alias: string
  /** 十六进制颜色。 */
  color: string
  /** 折线样式。 */
  linePattern: LinePattern
  /** 线宽。 */
  lineWidth: number
  /** 是否可见。 */
  visible: boolean
  /** 数值轴配置标记；当前渲染与 Python 导出仍为单轴，仅保存选择。 */
  axis?: AxisSide
}

/** 图表缩放状态，由 ECharts `dataZoom` 同步。 */
export interface ChartViewState {
  /** 数值轴缩放起点。 */
  zoomStartValue?: number | null
  /** 数值轴缩放终点。 */
  zoomEndValue?: number | null
}

/** 单张图表的模型。 */
export interface ChartModel {
  /** 图表唯一 id。 */
  id: string
  /** 标题。 */
  title: string
  /** 网格布局列坐标（单位：栅格）。 */
  x: number
  /** 网格布局行坐标。 */
  y: number
  /** 宽度（最小 4）。 */
  w: number
  /** 高度（最小 4）。 */
  h: number
  /** 曲线样式列表。 */
  curveStyles: ChartCurveStyle[]
  /** 是否参加时间轴联动；运行时缺省为 true。 */
  linked?: boolean
  /** 时间轴标题；运行时缺省为 time (s)。 */
  xLabel?: string
  /** 左侧数值轴标题。 */
  yLabel?: string
  /** 左侧数值轴下限；省略则自动取值。 */
  yMin?: number
  /** 左侧数值轴上限；同时给出上下限时必须递增。 */
  yMax?: number
  /** 右侧数值轴标题；仅存在右轴曲线时显示。 */
  yRightLabel?: string
  /** 右侧数值轴下限；省略则自动取值。 */
  yRightMin?: number
  /** 右侧数值轴上限。 */
  yRightMax?: number
  /** 是否显示图例；运行时缺省为 true。 */
  legend?: boolean
  /** 缩放状态。 */
  viewState?: ChartViewState
}

/** 绘图页网格布局项，由 GridStack 的节点转换。 */
export interface LayoutItem {
  /** 列坐标。 */
  x: number
  /** 行坐标。 */
  y: number
  /** 宽度。 */
  w: number
  /** 高度。 */
  h: number
  /** 布局项 id，取图表 id。 */
  i: string
  /** 最小宽度。 */
  minW?: number
  /** 最小高度。 */
  minH?: number
}

/** 每条轨迹的时间变换；事件锚点使用原始时间（秒）。 */
export type TimeTransform =
  | { origin: 'raw'; offset: number }
  | { origin: 'start'; offset: number }
  | { origin: 'event'; eventTime: number; offset: number }

/** 可比较的轨迹。颜色和时间规则在所有面板共用。 */
export interface PlotRun {
  /** 登记的数据源稳定身份，来源位置通过 source.relativePath 查询。 */
  sourceId: string
  /** 文件里的整数批次号；与 sourceId 一起标识轨迹。 */
  batch: number
  /** 图例中使用的轨迹显示名称。 */
  name: string
  /** #rrggbb 颜色；默认组织曲线时用于跨面板保持一致。 */
  color: string
  /** 此轨迹的显示时间变换，作用于所有面板。 */
  time: TimeTransform
}

/** GUI、脚本结果与 Python 导出共享的独立绘图页配置。 */
export interface PlotView {
  /** 视图格式版本，必须显式提供字面量 1。 */
  version: 1
  /** 参与视图的轨迹，不可重复 sourceId + batch。 */
  runs: PlotRun[]
  /** 面板列表，每条曲线必须引用 runs 里的轨迹。 */
  charts: ChartModel[]
  /** 页内时间轴联动；各面板还可单独解除。 */
  syncCharts: boolean
  /** 正整数显示降采样上限，不影响 Python 导出原始点数。 */
  maxPoints: number
  /** 缺失轨迹/变量时，warn 跳过并报告；strict 拒绝整个候选视图。 */
  missing: 'warn' | 'strict'
}

/** 已发现的 source 及完整结构；不包含降采样曲线。 */
export interface PlotSource extends DataSourceSummary {
  /** 所属资源根的稳定身份。 */
  rootId: string
  /** 相对于资源根的位置，脚本按它筛选文件。 */
  relativePath: string
  /** 服务端登记的实际文件路径。 */
  path: string
  structure: FileStructure
}

/** 外部脚本上下文；查询规则使用标准数组 filter 与完整列名。 */
export interface PlotContext {
  /** 用户明确添加的资源根。 */
  roots: { id: string; path: string; kind: 'file' | 'directory' }[]
  /** 可用 source 及完整批次/列结构，供 filter、find 等选择。 */
  sources: PlotSource[]
}

/** 本地 TS 模块默认导出的函数；返回完整视图，成功校验后整体应用。 */
export type PlotScript = (context: PlotContext) => PlotView | Promise<PlotView>
export interface PlotResult {
  view: PlotView
  warnings: string[]
}
export interface WorkspaceLoad {
  view: PlotView | null
  warnings: string[]
}

/**
 * 端口关联状态：`exact` 为唯一命中、`inferred` 为按类别与执行顺序推断、`unlinked` 为未关联。
 */
export type ArtifactStatus = 'exact' | 'inferred' | 'unlinked'

/** 列到端口匹配的可信度，取值与 `ArtifactStatus` 的前两项一致。 */
export type ArtifactConfidence = 'exact' | 'inferred'

/** 编译产物 IR 中的一段端口声明，字段名与 IR 保持一致。 */
export interface ArtifactPort {
  /** 端口短名。 */
  name: string
  /** 端口路径 `owner::port`。 */
  path: string
  /** 维数，标量为 `[1]`。 */
  dim?: number[]
  /** 数据类型，例如 `Float`。 */
  dtype?: string
  /** 端口类别，取 core 的字面量（含 `dstate`）。 */
  kind?: string
  /** 端口描述。 */
  description?: string
  /** 单位，缺省表示无单位。 */
  unit?: string
  /** 流形，例如 `SO3`。 */
  manifold?: string
  /** 流形表示，例如 `Quaternion`。 */
  representation?: string
  /** 参数默认值。 */
  default_value?: unknown
}

/** 一条记录列解析到的端口。 */
export interface ColumnPortMatch {
  /** 端口路径 `owner::port`。 */
  portPath: string
  /** 所属编译单元路径。 */
  component: string
  /** 已验证的模型资源与系统身份。 */
  modelResourceId?: string
  modelIdentity?: string
  indices?: number[]
  /** 匹配可信度。 */
  confidence: ArtifactConfidence
}

/** `GET /api/artifact` 的响应：一个数据源的产物解析结果。 */
export interface ArtifactResolution {
  /** 关联状态。 */
  modelResourceId?: string
  modelIdentity?: string
  status: ArtifactStatus
  /** 命中的产物根目录，未命中时缺省。 */
  root?: string
  /** 命中的 manifest 路径，未命中时缺省。 */
  manifestPath?: string
  /** 命中的系统 IR 路径，未命中时缺省。 */
  systemIrPath?: string
  /** 后端键，来自记录元数据。 */
  backendKey?: string
  /** 编译单元键。 */
  systemKey?: string
  /** 解析过程中的告警，例如校验和不匹配。 */
  warnings: string[]
}

/** `GET /api/artifact/ports` 的响应：端口清单与列匹配表。 */
export interface ArtifactPortsResponse {
  /** 端口列表。 */
  ports: ArtifactPort[]
  /** 列名到端口匹配的映射。 */
  columns: Record<string, ColumnPortMatch>
}

/** 登记脚本文件的读取与保存响应。 */
export interface ScriptFile {
  /** 登记的相对文件标识。 */
  id: string
  /** 当前磁盘内容。 */
  content: string
  /** 内容 SHA-256，用于乐观保存。 */
  revision: string
  /** 类型文件只读。 */
  readonly: boolean
}
