import { computed } from 'vue'
import { useSeriesStore } from '../stores/seriesStore'
import type { ChartCurveStyle } from '../types'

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
          label: style.alias || curveRef.defaultLabel,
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
