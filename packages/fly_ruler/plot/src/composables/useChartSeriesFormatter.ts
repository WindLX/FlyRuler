/**
 * 把曲线样式整理成图例项（别名、颜色、线型与可见性）。
 */
import { computed } from 'vue'

import { useSeriesStore } from '@/stores/seriesStore'
import type { ChartCurveStyle } from '@/types'
import { formatCurveShortLabel } from '@/utils/display'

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
      if (!curveRef) {
        return []
      }

      return [
        {
          key: style.curveKey,
          label: style.alias || formatCurveShortLabel(style.curveKey, curveRef),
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
