import type { CurveMetadata, PanelConfig, Range } from '@/types'

export function dataBounds(
  panel: Pick<PanelConfig, 'x_scale' | 'curves'>,
  curves: Record<string, CurveMetadata>,
): Range {
  const log = panel.x_scale === 'log'
  const metadata = panel.curves.map((id) => curves[id])
  const lows = metadata.flatMap((item) => {
    const value = log ? item?.positive_xmin : item?.xmin
    return value == null ? [] : [value]
  })
  const highs = metadata.flatMap((item) => {
    const value = log ? item?.positive_xmax : item?.xmax
    return value == null ? [] : [value]
  })
  if (!lows.length || !highs.length) return log ? null : [0, 1]
  return [Math.min(...lows), Math.max(...highs)]
}

export function viewRange(
  panel: Pick<PanelConfig, 'x_scale' | 'curves' | 'x_min' | 'x_max'>,
  curves: Record<string, CurveMetadata>,
  requested: Range,
): Range {
  const domain = dataBounds(panel, curves)
  if (!domain) return null
  if (!requested && panel.x_min === null && panel.x_max === null && panel.x_scale === 'linear')
    return null
  let low = requested?.[0] ?? panel.x_min ?? domain[0]
  const high = requested?.[1] ?? panel.x_max ?? domain[1]
  // A linear peer can share a window starting at/below zero with this logarithmic panel.
  if (panel.x_scale === 'log' && low <= 0) low = domain[0]
  return low < high ? [low, high] : null
}
