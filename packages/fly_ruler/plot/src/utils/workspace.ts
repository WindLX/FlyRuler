/**
 * 工作区派生工具：曲线键、曲线标签、图表 id、默认曲线样式与颜色分配。
 */
import type { ChartCurveStyle, CurveKey, CurveSelection } from '@/types'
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
 * 生成曲线唯一键 `sourceId::batch::column`。
 */
export function createCurveKey(sourceId: string, batch: number, column: string): CurveKey {
  return `${sourceId}::${batch}::${column}`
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
  const column = curveKey.split('::').slice(2).join('::')
  return {
    curveKey,
    alias: '',
    color: pickCurveColor(column),
    linePattern: 'solid',
    lineWidth: 2,
    visible: true,
  }
}

/**
 * 从曲线键反解出选择信息。
 *
 * @param curveKey 形如 `sourceId::batch::column`（列名自身可含 `::`）。
 * @returns 解析成功的 `CurveSelection`；格式非法时返回 `null`。
 */
export function selectionFromCurveKey(curveKey: CurveKey): CurveSelection | null {
  const [sourceId, batchText, ...columnParts] = curveKey.split('::')
  const column = columnParts.join('::')
  const batch = Number(batchText)
  if (!sourceId || !batchText || !column || !Number.isInteger(batch)) {
    return null
  }
  return {
    sourceId,
    batch,
    column,
  }
}

/** 按列名哈希从调色板稳定选色。 */
function pickCurveColor(seed: string): string {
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
