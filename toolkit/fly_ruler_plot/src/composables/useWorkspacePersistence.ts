import { watch } from 'vue'
import { useCatalogStore } from '../stores/catalogStore'
import { useChartStore } from '../stores/chartStore'
import { useSeriesStore } from '../stores/seriesStore'
import { useUiStore } from '../stores/uiStore'
import type { ChartModel } from '../types'

const STORAGE_KEY = 'flyruler-plot-workspace-v2'

type WorkspaceSnapshot = {
  theme: 'dark' | 'light'
  leftPanelOpen: boolean
  rightPanelOpen: boolean
  basketOpen: boolean
  basketDockExpanded: boolean
  loadedSourceIds: string[]
  activeSourceId: string | null
  primaryBatchBySource: Record<string, number>
  selectedBatchesBySource: Record<string, number[]>
  charts: ChartModel[]
  selectedChartId: string | null
  syncCharts: boolean
  basketCurveKeys: string[]
  queryWindow: { start: number; end: number } | null
  maxPoints: number
}

export function useWorkspacePersistence() {
  const catalogStore = useCatalogStore()
  const chartStore = useChartStore()
  const seriesStore = useSeriesStore()
  const uiStore = useUiStore()

  function readSnapshot(): WorkspaceSnapshot | null {
    const raw = window.localStorage.getItem(STORAGE_KEY)
    if (!raw) {
      return null
    }
    try {
      return JSON.parse(raw) as WorkspaceSnapshot
    } catch {
      return null
    }
  }

  function persist() {
    const snapshot: WorkspaceSnapshot = {
      theme: uiStore.theme,
      leftPanelOpen: uiStore.leftPanelOpen,
      rightPanelOpen: uiStore.rightPanelOpen,
      basketOpen: uiStore.basketOpen,
      basketDockExpanded: uiStore.basketDockExpanded,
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

    window.localStorage.setItem(STORAGE_KEY, JSON.stringify(snapshot))
  }

  async function hydrate() {
    const snapshot = readSnapshot()
    if (!snapshot) {
      return
    }

    uiStore.hydrateWorkspace(snapshot)
    chartStore.hydrateWorkspace(snapshot)
    seriesStore.hydrateWorkspace({
      ...snapshot,
      chartCurveKeys: snapshot.charts.flatMap((chart: ChartModel) =>
        chart.curveStyles.map((curveStyle) => curveStyle.curveKey),
      ),
    })
    await catalogStore.hydrateWorkspace(snapshot)
  }

  watch(
    [
      () => uiStore.theme,
      () => uiStore.leftPanelOpen,
      () => uiStore.rightPanelOpen,
      () => uiStore.basketOpen,
      () => uiStore.basketDockExpanded,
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
      persist()
    },
    { deep: true },
  )

  return {
    hydrate,
  }
}
