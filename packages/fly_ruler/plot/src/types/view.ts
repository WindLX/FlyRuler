/** Shared validation: scripts, snapshots and exports use the same view contract. */
import { z } from 'zod'
import { DEFAULT_MAX_POINTS, type PlotView, type CurveSelection } from './index.ts'

export function curveKey(sourceId: string, batch: number, column: string): string {
  return JSON.stringify([sourceId, batch, column])
}
export function decodeCurveKey(key: string): CurveSelection {
  const [sourceId, batch, column] = z
    .tuple([z.string(), z.number().int(), z.string()])
    .parse(JSON.parse(key))
  return { sourceId, batch, column }
}
const finite = z.number().finite()
const time = z.discriminatedUnion('origin', [
  z.object({ origin: z.literal('raw'), offset: finite }),
  z.object({ origin: z.literal('start'), offset: finite }),
  z.object({ origin: z.literal('event'), eventTime: finite, offset: finite }),
])
export const plotViewSchema = z.object({
  version: z.literal(1),
  runs: z.array(
    z.object({
      sourceId: z.string().min(1),
      batch: z.number().int(),
      name: z.string(),
      color: z.string().regex(/^#[0-9a-fA-F]{6}$/),
      time,
    }),
  ),
  charts: z.array(
    z.object({
      id: z.string().min(1),
      title: z.string(),
      x: z.number().int().nonnegative(),
      y: z.number().int().nonnegative(),
      w: z.number().int().min(4).max(12),
      h: z.number().int().min(4),
      linked: z.boolean().default(true),
      xLabel: z.string().default('time (s)'),
      yLabel: z.string().default(''),
      yMin: finite.optional(),
      yMax: finite.optional(),
      yRightLabel: z.string().optional(),
      yRightMin: finite.optional(),
      yRightMax: finite.optional(),
      legend: z.boolean().default(true),
      curveStyles: z.array(
        z.object({
          curveKey: z.string(),
          alias: z.string(),
          color: z.string().regex(/^#[0-9a-fA-F]{6}$/),
          linePattern: z.enum(['solid', 'dashed', 'dotted']),
          lineWidth: finite.positive(),
          visible: z.boolean(),
          axis: z.enum(['left', 'right']).optional(),
        }),
      ),
      viewState: z
        .object({
          zoomStartValue: finite.nullable().optional(),
          zoomEndValue: finite.nullable().optional(),
        })
        .optional(),
    }),
  ),
  syncCharts: z.boolean().default(true),
  maxPoints: z.number().int().positive().default(DEFAULT_MAX_POINTS),
  missing: z.enum(['warn', 'strict']).default('warn'),
  theme: z.enum(['dark', 'light']).optional(),
  leftPanelOpen: z.boolean().optional(),
  rightPanelOpen: z.boolean().optional(),
  artifactRoots: z.record(z.string(), z.string()).optional(),
})
export function parsePlotView(input: unknown): PlotView {
  const view = plotViewSchema.parse(input)
  const ids = new Set<string>()
  const runs = new Set<string>()
  for (const run of view.runs) {
    const key = JSON.stringify([run.sourceId, run.batch])
    if (runs.has(key)) throw new Error(`Duplicate trajectory: ${key}`)
    runs.add(key)
  }
  for (const chart of view.charts) {
    if (ids.has(chart.id)) throw new Error(`Duplicate panel: ${chart.id}`)
    ids.add(chart.id)
    if (chart.x + chart.w > 12) throw new Error(`Panel outside grid: ${chart.id}`)
    if (chart.yMin !== undefined && chart.yMax !== undefined && chart.yMin >= chart.yMax)
      throw new Error(`Invalid y range: ${chart.id}`)
    if (
      chart.yRightMin !== undefined &&
      chart.yRightMax !== undefined &&
      chart.yRightMin >= chart.yRightMax
    )
      throw new Error(`Invalid right y range: ${chart.id}`)
    const range = chart.viewState
    if (
      range?.zoomStartValue != null &&
      range.zoomEndValue != null &&
      range.zoomStartValue >= range.zoomEndValue
    )
      throw new Error(`Invalid time range: ${chart.id}`)
    const keys = new Set<string>()
    for (const style of chart.curveStyles) {
      const ref = decodeCurveKey(style.curveKey)
      if (keys.has(style.curveKey)) throw new Error(`Duplicate curve: ${style.curveKey}`)
      keys.add(style.curveKey)
      if (!runs.has(JSON.stringify([ref.sourceId, ref.batch])))
        throw new Error(`Curve has no trajectory: ${style.curveKey}`)
    }
  }
  return view
}
