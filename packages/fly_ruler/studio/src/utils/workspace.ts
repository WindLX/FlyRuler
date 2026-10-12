/**
 * 工作区派生工具：曲线键、曲线标签、图表 id、默认曲线样式与颜色分配。
 */
import type { ChartCurveStyle, CurveKey, CurveSelection, PlotRun } from '@/types'
import { translate } from '@/i18n'

/** 曲线默认配色板，按列名哈希稳定取色。 */
const PALETTE = [
  '#38BDF8',
  '#22C55E',
  '#F59E0B',
  '#F97316',
  '#A78BFA',
  '#F43F5E',
  '#06B6D4',
  '#84CC16',
]

/**
 * 生成曲线唯一键 `JSON [sourceId, batch, column]`。
 */
export function createCurveKey(sourceId: string, batch: number, column: string): CurveKey {
  return JSON.stringify([sourceId, batch, column])
}

/**
 * 生成曲线默认标签，形如 `[sourceId] B0 · column`。
 */
export function buildCurveLabel(sourceId: string, batch: number, column: string): string {
  return `[${sourceId}] B${batch} · ${column}`
}

/** 生成带时间戳与随机后缀的图表 id。 */
export function createChartId(): string {
  return `chart-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`
}

/** 返回图表默认标题（走 i18n，`_curveCount` 为预留参数）。 */
export function makeChartTitle(_curveCount: number): string {
  return translate('chart.defaultTitle')
}

/**
 * 为曲线生成默认样式：空别名、按列名哈希取色、实线、线宽 2、可见。
 */
export function createChartCurveStyle(curveKey: CurveKey): ChartCurveStyle {
  const selection = selectionFromCurveKey(curveKey)
  const seed = JSON.stringify([selection?.sourceId, selection?.batch])
  return {
    curveKey,
    alias: '',
    color: pickCurveColor(seed),
    linePattern: 'solid',
    lineWidth: 2,
    visible: true,
  }
}

/**
 * 从曲线键反解出选择信息。
 *
 * @param curveKey 形如 `JSON [sourceId, batch, column]`（列名自身可含 `::`）。
 * @returns 解析成功的 `CurveSelection`；格式非法时返回 `null`。
 */
export function selectionFromCurveKey(curveKey: CurveKey): CurveSelection | null {
  const tuple: unknown = JSON.parse(curveKey)
  if (!Array.isArray(tuple) || tuple.length !== 3) return null
  const [sourceId, batch, column] = tuple as unknown[]
  if (
    typeof sourceId !== 'string' ||
    typeof batch !== 'number' ||
    !Number.isInteger(batch) ||
    typeof column !== 'string'
  )
    return null
  return { sourceId, batch, column }
}

/**
 * 生成一条轨迹记录，形如 `sourceId [batch]`。
 *
 * 轨迹只承载「数据源 + 批次」这一层身份：脚本上下文、快照与 Python 导出都需要它，
 * 且视图校验要求每条曲线都必须有对应轨迹（见 `@/types/view` 的 `Curve has no trajectory`）。
 */
export function createPlotRun(sourceId: string, batch: number): PlotRun {
  return {
    sourceId,
    batch,
    name: `${sourceId} [${batch}]`,
    color: pickCurveColor(JSON.stringify([sourceId, batch])),
    time: { origin: 'raw', offset: 0 },
  }
}

/**
 * 把曲线选择补进轨迹列表，保证「每条曲线都有轨迹」这一不变量。
 *
 * @param runs 已有轨迹。
 * @param selections 需要确保存在的曲线选择。
 * @returns 去重（按数据源 + 批次）后的轨迹列表。
 */
export function mergeRuns(runs: PlotRun[], selections: CurveSelection[]): PlotRun[] {
  const merged = [...runs]
  const seen = new Set(merged.map((run) => JSON.stringify([run.sourceId, run.batch])))
  for (const selection of selections) {
    const key = JSON.stringify([selection.sourceId, selection.batch])
    if (seen.has(key)) continue
    seen.add(key)
    merged.push(createPlotRun(selection.sourceId, selection.batch))
  }
  return merged
}

/** 按列名哈希从调色板稳定选色。 */
export function pickCurveColor(seed: string): string {
  return PALETTE[Math.abs(hash(seed)) % PALETTE.length] ?? PALETTE[0]!
}

/** 32 位字符串哈希（djb2 变体）。 */
function hash(value: string): number {
  let output = 0
  for (let index = 0; index < value.length; index += 1) {
    output = (output << 5) - output + value.charCodeAt(index)
    output |= 0
  }
  return output
}
