/**
 * 图表 store：管理图表卡片列表、网格布局、图表选择（单选与 Ctrl/Cmd 多选）、每条曲线的样式与
 * 缩放视图状态，以及多图同步开关。
 *
 * 选择模型：`selectedChartIds` 是当前被选中的全部图表（普通点击只留一个，组合键点击叠加），
 * `activeChartId` 是其中「正在被检查器编辑」的那一个。数据源面板把新曲线加入所有选中的图表。
 */
import { defineStore } from 'pinia'
import { currentDocumentStoreId } from '@/composables/documentContext'
import { computed, ref } from 'vue'
import type { ChartCurveStyle, ChartModel, ChartViewState, CurveKey, LayoutItem } from '@/types'
import { createChartCurveStyle, createChartId, makeChartTitle } from '@/utils/workspace'

/** 新建图表的默认网格尺寸（宽 6、高 5 个网格单位）。 */
const DEFAULT_CHART_SIZE = { w: 12, h: 4 }

/**
 * 图表状态容器（Pinia setup store）。
 *
 * state：`charts` 图表列表、`selectedChartIds` 选中集合、`activeChartId` 检查器目标、
 * `syncCharts` 缩放同步开关、`pulseCounts` 每张图表的「新曲线加入」脉冲计数。
 * getters：`selectedChart`（活动图表）、`selectedCharts`、`selectionCount`、`layout`。
 */
export function useChartStore(documentId = currentDocumentStoreId()) {
  return defineStore(`chart:${documentId}`, () => {
    const charts = ref<ChartModel[]>([])
    const selectedChartIds = ref<Set<string>>(new Set())
    const activeChartId = ref<string | null>(null)
    const syncCharts = ref(true)
    const pulseCounts = ref<Record<string, number>>({})

    /** 当前选中的全部图表，按图表列表顺序排列。 */
    const selectedCharts = computed<ChartModel[]>(() =>
      charts.value.filter((chart) => selectedChartIds.value.has(chart.id)),
    )

    /** 检查器正在编辑的图表：活动图表若已被删除则回退到选中集合中的第一张。 */
    const selectedChart = computed<ChartModel | null>(() => {
      const active = charts.value.find((chart) => chart.id === activeChartId.value)
      if (active) {
        return active
      }
      return selectedCharts.value[0] ?? null
    })

    /** 选中图表数量，界面据此决定「已选中 / 请先新建图表」两种引导。 */
    const selectionCount = computed(() => selectedCharts.value.length)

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
     * 判断某张图表是否被选中。
     *
     * @param chartId 图表 id。
     * @returns 是否在选中集合中。
     */
    function isSelected(chartId: string): boolean {
      return selectedChartIds.value.has(chartId)
    }

    /**
     * 取某张图表的脉冲计数，供卡片在加入曲线后播放 800ms 高亮。
     *
     * @param chartId 图表 id。
     * @returns 累计脉冲次数；从未脉冲时返回 0。
     */
    function pulseCountOf(chartId: string): number {
      return pulseCounts.value[chartId] ?? 0
    }

    /** 递增指定图表的脉冲计数。 */
    function bumpPulse(chartIds: string[]) {
      if (chartIds.length === 0) {
        return
      }
      const next = { ...pulseCounts.value }
      for (const chartId of chartIds) {
        next[chartId] = (next[chartId] ?? 0) + 1
      }
      pulseCounts.value = next
    }

    /** 把选中集合收敛为仍然存在的图表。 */
    function pruneSelection() {
      const ids = new Set(charts.value.map((chart) => chart.id))
      const next = new Set([...selectedChartIds.value].filter((id) => ids.has(id)))
      selectedChartIds.value = next
      if (activeChartId.value && !ids.has(activeChartId.value)) {
        activeChartId.value = charts.value.find((chart) => next.has(chart.id))?.id ?? null
      }
    }

    /**
     * 新建图表并选中它。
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
        linked: true,
        xLabel: 'time (s)',
        yLabel: '',
        legend: true,
      }

      charts.value = [...charts.value, newChart]
      selectedChartIds.value = new Set([id])
      activeChartId.value = id
      return id
    }

    /** 删除图表；被删图表同时从选中集合移除，活动图表回退到剩余选中项。 */
    function removeChart(chartId: string) {
      charts.value = charts.value.filter((chart) => chart.id !== chartId)
      const next = new Set(selectedChartIds.value)
      next.delete(chartId)
      selectedChartIds.value = next
      pruneSelection()
    }

    /**
     * 选择图表。
     *
     * @param chartId 目标图表 id；传 `null` 表示清空选择。
     * @param options `additive` 为 true 时叠加或移除（Ctrl/Cmd 点击），否则只保留这一张。
     */
    function selectChart(chartId: string | null, options: { additive?: boolean } = {}) {
      if (!chartId) {
        selectedChartIds.value = new Set()
        activeChartId.value = null
        return
      }

      if (options.additive) {
        const next = new Set(selectedChartIds.value)
        if (next.has(chartId)) {
          next.delete(chartId)
          activeChartId.value = next.has(activeChartId.value ?? '')
            ? activeChartId.value
            : (charts.value.find((chart) => next.has(chart.id))?.id ?? null)
        } else {
          next.add(chartId)
          activeChartId.value = chartId
        }
        selectedChartIds.value = next
        return
      }

      selectedChartIds.value = new Set([chartId])
      activeChartId.value = chartId
    }

    /** 清空图表选择。 */
    function clearSelection() {
      selectedChartIds.value = new Set()
      activeChartId.value = null
    }

    /**
     * 判断某张图表是否已经包含某条曲线。
     *
     * @param chartId 图表 id。
     * @param curveKey 曲线键。
     * @returns 是否已存在。
     */
    function hasCurve(chartId: string, curveKey: CurveKey): boolean {
      return (
        charts.value
          .find((chart) => chart.id === chartId)
          ?.curveStyles.some((style) => style.curveKey === curveKey) ?? false
      )
    }

    /**
     * 向指定图表追加曲线，已存在的曲线键会被跳过。
     *
     * @param chartId 图表 id。
     * @param curveKeys 待加入的曲线键。
     * @returns 实际新增的曲线数量。
     */
    function addCurvesToChart(chartId: string, curveKeys: CurveKey[]): number {
      const existing = new Set(
        charts.value
          .find((chart) => chart.id === chartId)
          ?.curveStyles.map((item) => item.curveKey) ?? [],
      )
      const additions = curveKeys
        .filter((curveKey) => !existing.has(curveKey))
        .map((curveKey) => createChartCurveStyle(curveKey))

      if (additions.length === 0) {
        return 0
      }

      charts.value = charts.value.map((chart) => {
        if (chart.id !== chartId) {
          return chart
        }
        const curveStyles = [...chart.curveStyles, ...additions]
        return {
          ...chart,
          title: chart.title || makeChartTitle(curveStyles.length),
          curveStyles,
        }
      })
      return additions.length
    }

    /**
     * 把曲线加入所有选中的图表，并对每张真正发生变化的图表触发一次脉冲。
     *
     * @param curveKeys 待加入的曲线键。
     * @returns `addedTo` 为实际新增了曲线的图表 id，`skipped` 为全部图表都已有该曲线的数量。
     */
    function addCurvesToSelected(curveKeys: CurveKey[]): { addedTo: string[]; skipped: number } {
      const targets = selectedCharts.value.map((chart) => chart.id)
      if (targets.length === 0 || curveKeys.length === 0) {
        return { addedTo: [], skipped: curveKeys.length }
      }

      const addedTo: string[] = []
      let addedCount = 0
      for (const chartId of targets) {
        const added = addCurvesToChart(chartId, curveKeys)
        if (added > 0) {
          addedTo.push(chartId)
          addedCount += added
        }
      }
      bumpPulse(addedTo)
      return { addedTo, skipped: targets.length * curveKeys.length - addedCount }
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
      charts.value = charts.value.map((chart) =>
        chart.id === chartId ? { ...chart, title } : chart,
      )
    }

    /** 局部更新某条曲线的样式（别名、颜色、线型、线宽、可见性、坐标轴）。 */
    function updateCurveStyle(
      chartId: string,
      curveKey: CurveKey,
      patch: Partial<ChartCurveStyle>,
    ) {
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
      const source = charts.value.find((chart) => chart.id === chartId)
      const linked = syncCharts.value && source?.linked !== false
      charts.value = charts.value.map((chart) =>
        chart.id === chartId || (linked && chart.linked !== false)
          ? {
              ...chart,
              viewState: { ...chart.viewState, ...patch },
            }
          : chart,
      )
    }

    /** 清空全部图表与选择状态。 */
    function clearAllCharts() {
      charts.value = []
      selectedChartIds.value = new Set()
      activeChartId.value = null
      pulseCounts.value = {}
    }

    /** 开关多图缩放同步。 */
    function setSyncCharts(value: boolean) {
      syncCharts.value = value
    }

    /** 局部更新图表自身的面板字段（标题、坐标轴标签、图例开关、同步开关）。 */
    function updatePanel(chartId: string, patch: Partial<Omit<ChartModel, 'id' | 'curveStyles'>>) {
      charts.value = charts.value.map((chart) =>
        chart.id === chartId ? { ...chart, ...patch } : chart,
      )
    }

    /** 把一条曲线连同样式从一个图表搬到另一个图表。 */
    function moveCurve(from: string, to: string, key: string) {
      if (from === to) return
      const style = charts.value
        .find((chart) => chart.id === from)
        ?.curveStyles.find((item) => item.curveKey === key)
      if (!style || !charts.value.some((chart) => chart.id === to)) return
      removeCurveFromChart(from, key)
      addCurvesToChart(to, [key])
      updateCurveStyle(to, key, style)
    }

    /** 用工作区快照恢复图表列表，并默认选中第一张图表。 */
    function hydrateWorkspace(snapshot: { charts: ChartModel[]; syncCharts: boolean }) {
      charts.value = snapshot.charts
      syncCharts.value = snapshot.syncCharts
      const first = snapshot.charts[0]?.id ?? null
      selectedChartIds.value = first ? new Set([first]) : new Set()
      activeChartId.value = first
      pulseCounts.value = {}
    }

    return {
      charts,
      layout,
      selectedChartIds,
      activeChartId,
      selectedChart,
      selectedCharts,
      selectionCount,
      syncCharts,
      pulseCounts,
      isSelected,
      pulseCountOf,
      addChart,
      removeChart,
      selectChart,
      clearSelection,
      hasCurve,
      addCurvesToChart,
      addCurvesToSelected,
      removeCurveFromChart,
      updateLayout,
      updateChartTitle,
      updateCurveStyle,
      updateChartViewState,
      clearAllCharts,
      setSyncCharts,
      hydrateWorkspace,
      updatePanel,
      moveCurve,
    }
  })()
}
