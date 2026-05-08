import type { ChartCurveStyle, CurveKey, CurveSelection } from '@/types'
import { translate } from '@/i18n'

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

export function createCurveKey(sourceId: string, batch: number, column: string): CurveKey {
  return `${sourceId}::${batch}::${column}`
}

export function buildCurveLabel(sourceId: string, batch: number, column: string): string {
  return `[${sourceId}] B${batch} · ${column}`
}

export function createChartId(): string {
  return `chart-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`
}

export function makeChartTitle(_curveCount: number): string {
  return translate('chart.defaultTitle')
}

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

function pickCurveColor(seed: string): string {
  return PALETTE[Math.abs(hash(seed)) % PALETTE.length] ?? PALETTE[0]!
}

function hash(value: string): number {
  let output = 0
  for (let index = 0; index < value.length; index += 1) {
    output = (output << 5) - output + value.charCodeAt(index)
    output |= 0
  }
  return output
}
