/**
 * 图表 store：管理图表卡片列表、网格布局、每条曲线的样式与缩放视图状态，以及多图同步开关。
 */
import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import type { ChartCurveStyle, ChartModel, ChartViewState, CurveKey, LayoutItem } from '@/types'
import { createChartCurveStyle, createChartId, makeChartTitle } from '@/utils/workspace'

/** 新建图表的默认网格尺寸（宽 6、高 5 个网格单位）。 */
const DEFAULT_CHART_SIZE = { w: 6, h: 5 }

/**
 * 图表状态容器（Pinia setup store）。
 *
 * state：`charts` 图表列表、`selectedChartId` 当前图表、`syncCharts` 缩放同步开关。
 * getters：`selectedChart`、`layout`（供网格布局组件消费的 `LayoutItem[]`）。
 */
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

  /**
   * 新建图表并选中。
   *
   * @param curveKeys 初始曲线，按顺序生成默认样式。
   * @returns 新图表 id。
   */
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

  /** 删除图表；若删的是当前图表则选中剩余第一个。 */
  function removeChart(chartId: string) {
    charts.value = charts.value.filter((chart) => chart.id !== chartId)
    if (selectedChartId.value === chartId) {
      selectedChartId.value = charts.value[0]?.id ?? null
    }
  }

  /** 切换当前选中的图表，传 `null` 表示取消选中。 */
  function selectChart(chartId: string | null) {
    selectedChartId.value = chartId
  }

  /** 向指定图表追加曲线，已存在的曲线键会被跳过。 */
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

  /** 从指定图表移除一条曲线。 */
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

  /**
   * 用网格布局组件回传的 `LayoutItem[]` 更新各图表坐标与尺寸；无变化时不触发写回。
   */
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

  /** 更新图表标题。 */
  function updateChartTitle(chartId: string, title: string) {
    charts.value = charts.value.map((chart) => (chart.id === chartId ? { ...chart, title } : chart))
  }

  /** 局部更新某条曲线的样式（别名、颜色、线型、线宽、可见性）。 */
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

  /** 合并写入图表的缩放视图状态（时间窗口与数值轴范围）。 */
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

  /** 清空全部图表与当前选中项。 */
  function clearAllCharts() {
    charts.value = []
    selectedChartId.value = null
  }

  /** 开关多图缩放同步。 */
  function setSyncCharts(value: boolean) {
    syncCharts.value = value
  }

  /** 把历史上自动生成的默认标题（中英文）就地换成当前语言下的新默认标题。 */
  function normalizeChartTitle(chart: ChartModel): ChartModel {
    const title = chart.title.trim()
    const isLegacyDefault =
      title === 'New Comparison' ||
      title === '新比较图表' ||
      /^Comparison \(\d+\)$/.test(title) ||
      /^比较图表 \(\d+\)$/.test(title)

    return isLegacyDefault ? { ...chart, title: makeChartTitle(chart.curveStyles.length) } : chart
  }

  /**
   * 从工作区快照恢复图表列表、当前图表与同步开关；标题会先做兼容性归一化。
   */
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
