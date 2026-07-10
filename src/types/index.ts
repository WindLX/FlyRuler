export type ThemeMode = 'dark' | 'light'
export type LinePattern = 'solid' | 'dashed' | 'dotted'
export type CurveKey = string

export interface CompiledModelMeta {
  backend?: string
  dt?: number
  source_code_snippet?: string
  n_x?: number
  n_u?: number
  n_y?: number
  execution_order?: string[]
}

export interface FileMetadata {
  backend?: string
  dt?: number
  n_x?: number
  n_u?: number
  n_y?: number
  execution_order?: string[]
  timestamp: string
  total_records: number
  save_timestamp: string
  columns: string[]
  compiled_model?: CompiledModelMeta
  live?: boolean
}

export interface DataSourceSummary {
  id: string
  name: string
  size: number
  metadata?: FileMetadata
}

export interface VariableNode {
  name?: string
  path?: string
  children?: VariableNode[]
  index?: string
}

export interface VariableTree {
  [category: string]: {
    [varName: string]: VariableNode[] | VariableNode
  }
}

export interface FileStructure {
  batches: number[]
  time_range: {
    min: number
    max: number
  }
  variables: VariableTree
  columns: string[]
}

export interface LoadedSource {
  summary: DataSourceSummary
  structure: FileStructure
}

export interface CurveRef {
  key: CurveKey
  sourceId: string
  batch: number
  column: string
  defaultLabel: string
}

export interface CurveStats {
  min: number
  max: number
  last: number
  start: number
  end: number
}

export interface CurveData {
  key: CurveKey
  sourceId: string
  batch: number
  column: string
  points: Array<[number, number]>
  stats?: CurveStats
}

export interface CurveSelection {
  sourceId: string
  batch: number
  column: string
}

export interface SeriesQueryRequest {
  selections: CurveSelection[]
  timeRange?: {
    start: number
    end: number
  }
  maxPoints?: number
}

export interface SeriesQueryResponse {
  series: CurveData[]
}

export interface CompareBasketItem {
  curveKey: CurveKey
}

export interface ChartCurveStyle {
  curveKey: CurveKey
  alias: string
  color: string
  linePattern: LinePattern
  lineWidth: number
  visible: boolean
}

export interface ChartViewState {
  zoomStart?: number
  zoomEnd?: number
  zoomStartValue?: number | null
  zoomEndValue?: number | null
}

export interface ChartModel {
  id: string
  title: string
  x: number
  y: number
  w: number
  h: number
  curveStyles: ChartCurveStyle[]
  viewState?: ChartViewState
}

export interface LayoutItem {
  x: number
  y: number
  w: number
  h: number
  i: string
  minW?: number
  minH?: number
}

export interface WorkspacePreferences {
  theme: ThemeMode
  leftPanelOpen: boolean
  rightPanelOpen: boolean
  basketOpen: boolean
  basketDockExpanded: boolean
}

export interface WorkspaceSnapshot extends Partial<WorkspacePreferences> {
  loadedSourceIds: string[]
  activeSourceId: string | null
  primaryBatchBySource: Record<string, number>
  selectedBatchesBySource: Record<string, number[]>
  charts: ChartModel[]
  selectedChartId: string | null
  syncCharts: boolean
  basketCurveKeys: string[]
  queryWindow: { start: number; end: number } | null
  maxPoints: number
  theme?: ThemeMode
}

export interface DialogRequest {
  open: boolean
  title: string
  description: string
  tone?: 'default' | 'danger'
  payload?:
    | { kind: 'remove-chart'; chartId: string }
    | { kind: 'clear-basket' }
    | { kind: 'remove-curve'; chartId: string; curveKey: CurveKey }
}

export interface ToastMessage {
  id: string
  title: string
  description?: string
  tone?: 'info' | 'success' | 'warning' | 'danger'
}
