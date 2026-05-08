import { onBeforeUnmount, watch } from 'vue'

import { getWorkspace, saveWorkspace } from '@/api/client'
import { useCatalogStore } from '@/stores/catalogStore'
import { useChartStore } from '@/stores/chartStore'
import { useSeriesStore } from '@/stores/seriesStore'
import { useUiStore } from '@/stores/uiStore'
import type { WorkspaceSnapshot } from '@/types'

const PERSIST_DELAY_MS = 180

export function useWorkspacePersistence() {
  const catalogStore = useCatalogStore()
  const chartStore = useChartStore()
  const seriesStore = useSeriesStore()
  const uiStore = useUiStore()

  let persistTimer: number | null = null
  let hydrated = false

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

  async function persistNow() {
    await saveWorkspace(buildSnapshot())
  }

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

  async function hydrate() {
    const snapshot = await getWorkspace()
    if (!snapshot) {
      hydrated = true
      return
    }

    uiStore.hydrateWorkspace(snapshot)
    chartStore.hydrateWorkspace(snapshot)
    seriesStore.hydrateWorkspace({
      ...snapshot,
      chartCurveKeys: snapshot.charts.flatMap((chart) =>
        chart.curveStyles.map((curveStyle) => curveStyle.curveKey),
      ),
    })
    await catalogStore.hydrateWorkspace(snapshot)
    hydrated = true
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
