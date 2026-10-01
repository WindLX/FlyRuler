/**
 * 工作区持久化：启动时从 `/api/workspace` 恢复各 store 状态，之后对关键状态做去抖保存。
 */
import { onBeforeUnmount, watch } from 'vue'

import { getWorkspace, saveWorkspace } from '@/api/client'
import { useCatalogStore } from '@/stores/catalogStore'
import { useChartStore } from '@/stores/chartStore'
import { useSeriesStore } from '@/stores/seriesStore'
import { useUiStore } from '@/stores/uiStore'
import type { WorkspaceSnapshot } from '@/types'

/** 状态变化到写盘之间的去抖窗口（毫秒）。 */
const PERSIST_DELAY_MS = 180

/**
 * 装配工作区快照的读取与保存。
 *
 * @returns `hydrate` 用于启动时恢复快照并预取已保存曲线；保存由内部 `watch` 去抖触发。
 */
export function useWorkspacePersistence() {
  const catalogStore = useCatalogStore()
  const chartStore = useChartStore()
  const seriesStore = useSeriesStore()
  const uiStore = useUiStore()

  let persistTimer: number | null = null
  let hydrated = false

  /** 从各 store 汇总出完整的工作区快照。 */
  function buildSnapshot(): WorkspaceSnapshot {
    return {
      theme: uiStore.theme,
      leftPanelOpen: uiStore.leftPanelOpen,
      rightPanelOpen: uiStore.rightPanelOpen,
      basketOpen: uiStore.basketOpen,
      loadedSourceIds: Object.keys(catalogStore.loadedSources),
      activeSourceId: catalogStore.activeSourceId,
      primaryBatchBySource: catalogStore.primaryBatchBySource,
      selectedBatchesBySource: catalogStore.selectedBatchesBySource,
      charts: chartStore.charts,
      selectedChartId: chartStore.selectedChartId,
      syncCharts: chartStore.syncCharts,
      basketCurveKeys: seriesStore.basketCurveKeys,
      queryWindow: seriesStore.queryWindow,
      maxPoints: seriesStore.maxPoints,
    }
  }

  /** 立即写回一次快照。 */
  async function persistNow() {
    await saveWorkspace(buildSnapshot())
  }

  /** 去抖调度保存；`hydrate` 完成前不触发，避免用空状态覆盖已有快照。 */
  function schedulePersist() {
    if (!hydrated) {
      return
    }

    if (persistTimer !== null) {
      window.clearTimeout(persistTimer)
    }

    persistTimer = window.setTimeout(() => {
      persistTimer = null
      void persistNow()
    }, PERSIST_DELAY_MS)
  }

  /** 读取快照并分发到各 store，随后预取快照中引用的曲线数据。 */
  async function hydrate() {
    try {
      const snapshot = await getWorkspace()
      if (!snapshot) {
        return
      }

      const chartCurveKeys = snapshot.charts.flatMap((chart) =>
        chart.curveStyles.map((curveStyle) => curveStyle.curveKey),
      )
      const persistedCurveKeys = [...new Set([...snapshot.basketCurveKeys, ...chartCurveKeys])]

      uiStore.hydrateWorkspace(snapshot)
      chartStore.hydrateWorkspace(snapshot)
      seriesStore.hydrateWorkspace({
        ...snapshot,
        chartCurveKeys,
      })
      await catalogStore.hydrateWorkspace(snapshot)

      if (persistedCurveKeys.length > 0) {
        void seriesStore.ensureCurveData(persistedCurveKeys).catch((cause) => {
          console.error('workspace curve preload failed', cause)
        })
      }
    } finally {
      hydrated = true
    }
  }

  watch(
    [
      () => uiStore.theme,
      () => uiStore.leftPanelOpen,
      () => uiStore.rightPanelOpen,
      () => uiStore.basketOpen,
      () => catalogStore.activeSourceId,
      () => catalogStore.loadedSources,
      () => catalogStore.primaryBatchBySource,
      () => catalogStore.selectedBatchesBySource,
      () => chartStore.charts,
      () => chartStore.selectedChartId,
      () => chartStore.syncCharts,
      () => seriesStore.basketCurveKeys,
      () => seriesStore.queryWindow,
      () => seriesStore.maxPoints,
    ],
    () => {
      schedulePersist()
    },
    { deep: true },
  )

  onBeforeUnmount(() => {
    if (persistTimer !== null) {
      window.clearTimeout(persistTimer)
    }
  })

  return {
    hydrate,
  }
}
