export interface CurveStyle {
  label: string
  color: string
  width: number
  line: 'solid' | 'dashed' | 'dotted'
  marker: boolean
  step: 'start' | 'middle' | 'end' | null
  visible: boolean
  axis: 'left' | 'right'
}
export interface PanelConfig {
  id: string
  curves: string[]
  title: string
  x_label: string
  y_label: string
  right_label: string
  x_link: string | null
  legend: boolean
  height: number
  x_min: number | null
  x_max: number | null
  y_min: number | null
  y_max: number | null
  right_min: number | null
  right_max: number | null
  x_scale: 'linear' | 'log'
  y_scale: 'linear' | 'log'
}
export interface Presentation {
  panels: PanelConfig[]
  curves: Record<string, CurveStyle>
  columns: number
}
export interface CurveMetadata {
  points: number
  xmin: number | null
  xmax: number | null
  positive_xmin: number | null
  positive_xmax: number | null
}
export interface Description {
  presentation: Presentation
  curves: Record<string, CurveMetadata>
  version: number
  encoding: string
}
export type Range = [number, number] | null
