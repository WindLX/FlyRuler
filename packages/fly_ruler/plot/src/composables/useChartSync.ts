/**
 * 多图缩放同步：通过 ECharts `connect`/`disconnect` 把同组图表绑定到统一缩放行为。
 */
import { onUnmounted, watch, type Ref } from 'vue'
import * as echarts from 'echarts/core'
import type { EChartsType } from 'echarts/core'

/** ECharts 同步组名。 */
const GROUP_NAME = 'flyruler-sync-group'
/** 当前已接入同步组的图表实例。 */
const connectedCharts = new Set<EChartsType>()

/** 从可能为 `{ chart }` 包装对象的 ref 值中取出真正的 ECharts 实例。 */
function resolveChartInstance(maybeChart: unknown): EChartsType | null {
  if (!maybeChart || typeof maybeChart !== 'object') {
    return null
  }

  const chart = maybeChart as { chart?: EChartsType }
  return chart.chart ?? null
}

/**
 * 让图表随 `syncEnabled` 加入/退出同步组，组件卸载时清理。
 *
 * @param chartRef 指向图表实例（或 `{ chart }` 包装）的 ref。
 * @param syncEnabled 同步开关，支持 ref 或 getter。
 */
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
