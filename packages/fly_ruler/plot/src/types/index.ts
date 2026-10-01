/**
 * `fr-plot` 前端共享类型：定义数据源、变量树、曲线、图表与工作区快照的对外契约，
 * 与 Parquet 列名契约 `category:path[index]`（系统列 `batch`/`step`/`time` 除外）保持一致。
 */

/**
 * 曲线降采样的默认目标点数，前后端共享的数值契约。
 *
 * 服务端在 `POST /api/series/query` 省略 `maxPoints`（或 `POST /api/data` 省略
 * `max_points`）时回退到该值，前端工作区快照缺失该字段时同样回退到该值。
 */
export const DEFAULT_MAX_POINTS = 1600

/** 界面主题。 */
export type ThemeMode = 'dark' | 'light'
/** 折线样式。 */
export type LinePattern = 'solid' | 'dashed' | 'dotted'
/** 曲线唯一键，形如 `sourceId::batch::column`。 */
export type CurveKey = string

/** 记录 Parquet 元数据里 `compiled_model` 字段的编译信息。 */
export interface CompiledModelMeta {
  /** 后端名称，例如 `NumPyBackend`。 */
  backend?: string
  /** 离散化步长（秒）。 */
  dt?: number
  /** 编译期生成的源码片段。 */
  source_code_snippet?: string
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

/** 数据源列表项，`id` 即文件名去掉 `.parquet`。 */
export interface DataSourceSummary {
  /** 数据源 id。 */
  id: string
  /** 展示名，当前与 `id` 相同。 */
  name: string
  /** 文件字节数。 */
  size: number
  /** 同名元数据文件内容，缺失时为 `undefined`。 */
  metadata?: FileMetadata
}

/** 变量树节点；数组形式用于 `category:path[index]` 这类带下标的分量。 */
export interface VariableNode {
  /** 变量名，仅部分场景使用。 */
  name?: string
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

/** 曲线引用，比较篮与图表样式都基于它。 */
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

/** 对比篮条目。 */
export interface CompareBasketItem {
  /** 纳入对比的曲线键。 */
  curveKey: CurveKey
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
}

/** 图表缩放状态，由 ECharts `dataZoom` 同步。 */
export interface ChartViewState {
  /** 百分比缩放起点。 */
  zoomStart?: number
  /** 百分比缩放终点。 */
  zoomEnd?: number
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
  /** 缩放状态。 */
  viewState?: ChartViewState
}

/** 栅格布局项，供 vue-grid-layout 使用。 */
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

/** 可持久化的界面偏好。 */
export interface WorkspacePreferences {
  /** 主题。 */
  theme: ThemeMode
  /** 左侧数据源面板是否展开。 */
  leftPanelOpen: boolean
  /** 右侧检查器是否展开。 */
  rightPanelOpen: boolean
  /** 对比篮是否展开。 */
  basketOpen: boolean
  /** 对比篮是否处于停靠展开态。 */
  basketDockExpanded: boolean
}

/** 工作区快照，服务端校验并落盘，前端 `hydrateWorkspace` 消费。 */
export interface WorkspaceSnapshot extends Partial<WorkspacePreferences> {
  /** 已加载的数据源 id。 */
  loadedSourceIds: string[]
  /** 当前激活的数据源 id。 */
  activeSourceId: string | null
  /** 每个数据源的主批次。 */
  primaryBatchBySource: Record<string, number>
  /** 每个数据源选中的批次列表。 */
  selectedBatchesBySource: Record<string, number[]>
  /** 图表列表。 */
  charts: ChartModel[]
  /** 当前选中的图表 id。 */
  selectedChartId: string | null
  /** 是否开启多图缩放同步。 */
  syncCharts: boolean
  /** 对比篮中的曲线键列表。 */
  basketCurveKeys: string[]
  /** 全局查询窗口（秒）。 */
  queryWindow: { start: number; end: number } | null
  /** 降采样上限。 */
  maxPoints: number
  /** 主题，显式重复声明以便独立读取。 */
  theme?: ThemeMode
}

/** 对话框请求。 */
export interface DialogRequest {
  /** 是否打开。 */
  open: boolean
  /** 标题。 */
  title: string
  /** 描述文本。 */
  description: string
  /** 语气，`danger` 用于破坏性操作。 */
  tone?: 'default' | 'danger'
  /** 确认后要执行的动作。 */
  payload?:
    | { kind: 'remove-chart'; chartId: string }
    | { kind: 'clear-basket' }
    | { kind: 'remove-curve'; chartId: string; curveKey: CurveKey }
}

/** 轻提示消息。 */
export interface ToastMessage {
  /** 唯一 id。 */
  id: string
  /** 标题。 */
  title: string
  /** 可选描述。 */
  description?: string
  /** 语气。 */
  tone?: 'info' | 'success' | 'warning' | 'danger'
}
