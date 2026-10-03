/**
 * 统一视图组合式函数：GUI、快照、外部脚本与导出共用同一份 `PlotView` 契约。
 *
 * 视图校验（`@/types/view`）要求「每条曲线都必须有对应轨迹」，因此构建视图时
 * 会把图表里的曲线选择补进轨迹列表，避免新交互下逐一勾选批次造成快照不可加载。
 */
import { getSourceStructure } from '@/api/client'
import { useArtifactStore } from '@/stores/artifactStore'
import { useCatalogStore } from '@/stores/catalogStore'
import { useChartStore } from '@/stores/chartStore'
import { useSeriesStore } from '@/stores/seriesStore'
import { useUiStore } from '@/stores/uiStore'
import { parsePlotView } from '@/types/view'
import { mergeRuns, selectionFromCurveKey } from '@/utils/workspace'
import type { PlotView, PlotResult, LoadedSource } from '@/types'

export function usePlotView() {
  const catalog = useCatalogStore()
  const charts = useChartStore()
  const series = useSeriesStore()
  const ui = useUiStore()
  const artifacts = useArtifactStore()

  /**
   * 由当前界面状态构建完整视图。
   *
   * @returns 通过 zod 校验的 `PlotView`，可直接用于快照、脚本与导出。
   */
  function buildView(): PlotView {
    const selections = charts.charts
      .flatMap((chart) => chart.curveStyles.map((style) => selectionFromCurveKey(style.curveKey)))
      .filter((selection) => selection !== null)
    const artifactRoots = artifacts.rootOverrides
    return parsePlotView({
      version: 1,
      runs: mergeRuns(series.runs, selections),
      charts: charts.charts,
      syncCharts: charts.syncCharts,
      maxPoints: series.maxPoints,
      missing: series.missing,
      theme: ui.theme,
      leftPanelOpen: ui.leftPanelOpen,
      rightPanelOpen: ui.rightPanelOpen,
      ...(Object.keys(artifactRoots).length > 0 ? { artifactRoots } : {}),
    })
  }

  /**
   * 应用一份视图（来自工作区快照或脚本运行结果）。
   *
   * 先预取全部数据源结构，任何一次请求失败都不会改动当前可见状态。
   *
   * @param result 脚本或工作区返回的视图与告警。
   * @throws 数据源不在目录中或结构请求失败时透传错误。
   */
  async function applyView(result: PlotResult) {
    const view = parsePlotView(result.view)
    // Prepare all structures before changing visible state. A failed request preserves the view.
    const prepared: Record<string, LoadedSource> = {}
    for (const sourceId of new Set(view.runs.map((run) => run.sourceId))) {
      const summary = catalog.catalog.find((source) => source.id === sourceId)
      if (!summary) throw new Error(`Missing source: ${sourceId}`)
      prepared[sourceId] = { summary, structure: await getSourceStructure(sourceId) }
    }
    const selections: Record<string, number[]> = {}
    for (const run of view.runs) (selections[run.sourceId] ??= []).push(run.batch)
    catalog.loadedSources = prepared
    catalog.selectedBatchesBySource = selections
    catalog.activeSourceId = view.runs[0]?.sourceId ?? null
    series.hydrateWorkspace({
      ...view,
      chartCurveKeys: view.charts.flatMap((chart) =>
        chart.curveStyles.map((style) => style.curveKey),
      ),
    })
    series.missing = view.missing
    charts.hydrateWorkspace(view)
    artifacts.reset()
    artifacts.rootOverrides = view.artifactRoots ?? {}
    ui.setTheme(view.theme ?? ui.theme)
    ui.setLeftPanelOpen(view.leftPanelOpen ?? ui.leftPanelOpen)
    ui.setRightPanelOpen(view.rightPanelOpen ?? ui.rightPanelOpen)
    series.warnings = result.warnings
  }

  return { buildView, applyView }
}
