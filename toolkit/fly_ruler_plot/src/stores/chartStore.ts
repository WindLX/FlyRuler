import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import type { ChartCurveStyle, ChartModel, ChartViewState, CurveKey, LayoutItem } from '@/types'
import { createChartCurveStyle, createChartId, makeChartTitle } from '@/utils/workspace'

const DEFAULT_CHART_SIZE = { w: 6, h: 5 }

export const useChartStore = defineStore('chart', () => {
  const charts = ref<ChartModel[]>([])
  const selectedChartId = ref<string | null>(null)
  const syncCharts = ref(false)

  const selectedChart = computed(
    () => charts.value.find((chart) => chart.id === selectedChartId.value) ?? null,
  )

  const layout = computed<LayoutItem[]>(() =>
    charts.value.map((chart) => ({
      x: chart.x,
      y: chart.y,
      w: chart.w,
      h: chart.h,
      i: chart.id,
      minW: 4,
      minH: 4,
    })),
  )

  function addChart(curveKeys: CurveKey[] = []) {
    const id = createChartId()
    const newChart: ChartModel = {
      id,
      title: makeChartTitle(curveKeys.length),
      x: 0,
      y: charts.value.length * 5,
      w: DEFAULT_CHART_SIZE.w,
      h: DEFAULT_CHART_SIZE.h,
      curveStyles: curveKeys.map((curveKey) => createChartCurveStyle(curveKey)),
      viewState: {},
    }

    charts.value = [...charts.value, newChart]
    selectedChartId.value = id
    return id
  }

  function removeChart(chartId: string) {
    charts.value = charts.value.filter((chart) => chart.id !== chartId)
    if (selectedChartId.value === chartId) {
      selectedChartId.value = charts.value[0]?.id ?? null
    }
  }

  function selectChart(chartId: string | null) {
    selectedChartId.value = chartId
  }

  function addCurvesToChart(chartId: string, curveKeys: CurveKey[]) {
    charts.value = charts.value.map((chart) => {
      if (chart.id !== chartId) {
        return chart
      }

      const existing = new Set(chart.curveStyles.map((item) => item.curveKey))
      const additions = curveKeys
        .filter((curveKey) => !existing.has(curveKey))
        .map((curveKey) => createChartCurveStyle(curveKey))

      const curveStyles = [...chart.curveStyles, ...additions]
      return {
        ...chart,
        title: chart.title || makeChartTitle(curveStyles.length),
        curveStyles,
      }
    })
  }

  function removeCurveFromChart(chartId: string, curveKey: CurveKey) {
    charts.value = charts.value.map((chart) =>
      chart.id === chartId
        ? {
            ...chart,
            curveStyles: chart.curveStyles.filter((item) => item.curveKey !== curveKey),
          }
        : chart,
    )
  }

  function updateLayout(nextLayout: LayoutItem[]) {
    const layoutMap = new Map(nextLayout.map((item) => [item.i, item]))
    let changed = false
    const nextCharts = charts.value.map((chart) => {
      const next = layoutMap.get(chart.id)
      if (!next) {
        return chart
      }
      if (chart.x === next.x && chart.y === next.y && chart.w === next.w && chart.h === next.h) {
        return chart
      }
      changed = true
      return {
        ...chart,
        x: next.x,
        y: next.y,
        w: next.w,
        h: next.h,
      }
    })
    if (!changed) {
      return
    }
    charts.value = nextCharts
  }

  function updateChartTitle(chartId: string, title: string) {
    charts.value = charts.value.map((chart) => (chart.id === chartId ? { ...chart, title } : chart))
  }

  function updateCurveStyle(chartId: string, curveKey: CurveKey, patch: Partial<ChartCurveStyle>) {
    charts.value = charts.value.map((chart) =>
      chart.id === chartId
        ? {
            ...chart,
            curveStyles: chart.curveStyles.map((curveStyle) =>
              curveStyle.curveKey === curveKey ? { ...curveStyle, ...patch } : curveStyle,
            ),
          }
        : chart,
    )
  }

  function updateChartViewState(chartId: string, patch: Partial<ChartViewState>) {
    charts.value = charts.value.map((chart) =>
      chart.id === chartId
        ? {
            ...chart,
            viewState: {
              ...(chart.viewState ?? {}),
              ...patch,
            },
          }
        : chart,
    )
  }

  function clearAllCharts() {
    charts.value = []
    selectedChartId.value = null
  }

  function setSyncCharts(value: boolean) {
    syncCharts.value = value
  }

  function normalizeChartTitle(chart: ChartModel): ChartModel {
    const title = chart.title.trim()
    const isLegacyDefault =
      title === 'New Comparison' ||
      title === '新比较图表' ||
      /^Comparison \(\d+\)$/.test(title) ||
      /^比较图表 \(\d+\)$/.test(title)

    return isLegacyDefault ? { ...chart, title: makeChartTitle(chart.curveStyles.length) } : chart
  }

  function hydrateWorkspace(snapshot: {
    charts?: ChartModel[]
    selectedChartId?: string | null
    syncCharts?: boolean
  }) {
    charts.value = (snapshot.charts ?? []).map((chart) => normalizeChartTitle(chart))
    selectedChartId.value = snapshot.selectedChartId ?? charts.value[0]?.id ?? null
    syncCharts.value = snapshot.syncCharts ?? false
  }

  return {
    charts,
    layout,
    selectedChartId,
    selectedChart,
    syncCharts,
    addChart,
    removeChart,
    selectChart,
    addCurvesToChart,
    removeCurveFromChart,
    updateLayout,
    updateChartTitle,
    updateCurveStyle,
    updateChartViewState,
    clearAllCharts,
    setSyncCharts,
    hydrateWorkspace,
  }
})
