/**
 * 把曲线样式整理成图例项（别名、颜色、线型与可见性）。
 */
import { computed } from 'vue'

import { useSeriesStore } from '@/stores/seriesStore'
import type { ChartCurveStyle } from '@/types'

/**
 * 生成图例数据。
 *
 * @param curveStyles 返回当前图表曲线样式的 getter。
 * @returns `legendItems` 为按样式顺序展开的图例项，未登记的曲线会被跳过。
 */
export function useChartSeriesFormatter(curveStyles: () => ChartCurveStyle[]) {
  const seriesStore = useSeriesStore()

  const legendItems = computed<
    Array<{
      key: string
      label: string
      color: string
      linePattern: string
      visible: boolean
    }>
  >(() =>
    curveStyles().flatMap((style) => {
      const curveRef = seriesStore.registry[style.curveKey]
      if (!curveRef) return []
      const run = seriesStore.runs.find(
        (run) => run.sourceId === curveRef.sourceId && run.batch === curveRef.batch,
      )
      if (!run) throw new Error(`Curve has no trajectory: ${style.curveKey}`)

      return [
        {
          key: style.curveKey,
          label: style.alias || `${run.name} · ${curveRef.column}`,
          color: style.color,
          linePattern: style.linePattern,
          visible: style.visible,
        },
      ]
    }),
  )

  return {
    legendItems,
  }
}
