import { onUnmounted, watch, type Ref } from 'vue'
import * as echarts from 'echarts/core'
import type { EChartsType } from 'echarts/core'

const GROUP_NAME = 'flyruler-sync-group'
const connectedCharts = new Set<EChartsType>()

function resolveChartInstance(maybeChart: unknown): EChartsType | null {
  if (!maybeChart || typeof maybeChart !== 'object') {
    return null
  }

  const chart = maybeChart as { chart?: EChartsType }
  return chart.chart ?? null
}

export function useChartSync(chartRef: Ref<unknown>, syncEnabled: Ref<boolean> | (() => boolean)) {
  const readSync = () => (typeof syncEnabled === 'function' ? syncEnabled() : syncEnabled.value)

  watch(
    [() => chartRef.value, readSync],
    ([nextChart, enabled]) => {
      const instance = resolveChartInstance(nextChart)
      if (!instance) {
        return
      }

      connectedCharts.add(instance)
      instance.group = enabled ? GROUP_NAME : ''
      if (enabled) {
        echarts.connect(GROUP_NAME)
      } else {
        echarts.disconnect(GROUP_NAME)
      }
    },
    { immediate: true },
  )

  onUnmounted(() => {
    const instance = resolveChartInstance(chartRef.value)
    if (instance) {
      instance.group = ''
      connectedCharts.delete(instance)
    }
    if (connectedCharts.size <= 1) {
      echarts.disconnect(GROUP_NAME)
    } else {
      echarts.connect(GROUP_NAME)
    }
  })
}
