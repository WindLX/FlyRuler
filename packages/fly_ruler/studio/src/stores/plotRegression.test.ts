import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { useSeriesStore } from './seriesStore'
import { useChartStore } from './chartStore'
import { useCatalogStore } from './catalogStore'
import { usePlotView } from '@/composables/usePlotView'
import { useChartOptionBuilder } from '@/composables/useChartOptionBuilder'
import { createCurveKey } from '@/utils/workspace'
import type { CurveData, SeriesQueryResponse, PlotView } from '@/types'
import { querySeries, getSourceStructure } from '@/api/client'
vi.mock('@/api/client', () => ({ querySeries: vi.fn(), getSourceStructure: vi.fn() }))
const key = createCurveKey('a/run.parquet', 0, 'y:value')
const run = {
  sourceId: 'a/run.parquet',
  batch: 0,
  name: 'A',
  color: '#38BDF8',
  time: { origin: 'start' as const, offset: 2 },
}
const datum = (value: number): CurveData => ({
  key,
  sourceId: run.sourceId,
  batch: 0,
  column: 'y:value',
  points: [
    [10, value],
    [11, value + 1],
  ],
})
function view(): PlotView {
  return {
    version: 1,
    runs: [run],
    charts: [
      {
        id: 'p',
        title: 'P',
        x: 0,
        y: 0,
        w: 12,
        h: 4,
        curveStyles: [
          {
            curveKey: key,
            alias: 'A',
            color: run.color,
            lineWidth: 2,
            linePattern: 'solid',
            visible: true,
          },
        ],
      },
    ],
    syncCharts: true,
    maxPoints: 1600,
    missing: 'warn',
  }
}
describe('view, refresh and time regression', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    vi.resetAllMocks()
  })
  it('late old data cannot overwrite a newer source revision', async () => {
    let finish!: (response: SeriesQueryResponse) => void
    vi.mocked(querySeries).mockImplementationOnce(
      () =>
        new Promise((resolve) => {
          finish = resolve
        }),
    )
    vi.mocked(querySeries).mockResolvedValueOnce({ series: [datum(99)] })
    const store = useSeriesStore()
    store.ensureCurveRef({ sourceId: run.sourceId, batch: 0, column: 'y:value' })
    const old = store.ensureCurveData([key])
    store.invalidateCache([run.sourceId])
    await store.ensureCurveData([key])
    finish({ series: [datum(1)] })
    await old
    expect(store.getCurveData(key)?.points[0]?.[1]).toBe(99)
  })
  it('request parameters stay attached to their original cache window', async () => {
    let finish!: (response: SeriesQueryResponse) => void
    vi.mocked(querySeries).mockImplementationOnce(
      () =>
        new Promise((resolve) => {
          finish = resolve
        }),
    )
    const store = useSeriesStore()
    store.ensureCurveRef({ sourceId: run.sourceId, batch: 0, column: 'y:value' })
    store.setQueryWindow({ start: 10, end: 12 })
    const load = store.ensureCurveData([key])
    store.setQueryWindow({ start: 20, end: 22 })
    finish({ series: [datum(1)] })
    await load
    expect(store.getCurveData(key)).toBeNull()
    store.setQueryWindow({ start: 10, end: 12 })
    expect(store.getCurveData(key)?.points).toEqual(datum(1).points)
  })
  it('failed view preparation leaves GUI edits untouched', async () => {
    const charts = useChartStore()
    const id = charts.addChart()
    charts.updateChartTitle(id, 'Keep me')
    useCatalogStore().catalog = [{ id: run.sourceId, name: 'A', size: 1 }]
    vi.mocked(getSourceStructure).mockRejectedValue(new Error('unavailable'))
    const before = JSON.stringify(charts.charts)
    await expect(usePlotView().applyView({ view: view(), warnings: [] })).rejects.toThrow(
      'unavailable',
    )
    expect(JSON.stringify(charts.charts)).toBe(before)
  })
  it('keeps saved charts and curves visible for missing sources, then rehydrates them when restored', async () => {
    const charts = useChartStore()
    const catalog = useCatalogStore()
    const series = useSeriesStore()
    const saved = view()

    const first = await usePlotView().applyView(
      { view: saved, warnings: [] },
      { allowMissingSources: true },
    )
    expect(first.missingSources).toEqual([run.sourceId])
    expect(charts.charts[0]?.curveStyles[0]?.curveKey).toBe(key)
    expect(series.runs).toEqual([run])

    catalog.catalog = [{ id: run.sourceId, name: 'A', size: 1 }]
    vi.mocked(getSourceStructure).mockResolvedValue({
      batches: [0],
      batchStarts: { '0': 0 },
      columns: ['y:value'],
      variables: {},
      time_range: { min: 0, max: 10 },
    })
    const restored = await usePlotView().applyView(
      { view: saved, warnings: [] },
      { allowMissingSources: true },
    )
    expect(restored.missingSources).toEqual([])
    expect(catalog.loadedSources[run.sourceId]?.summary.id).toBe(run.sourceId)
    expect(charts.charts[0]?.curveStyles[0]?.curveKey).toBe(key)
  })
  it('unlinking one panel preserves other time links and independent y ranges', () => {
    const store = useChartStore()
    const a = store.addChart()
    const b = store.addChart()
    const c = store.addChart()
    store.updatePanel(b, { linked: false, yMin: -5, yMax: 5 })
    store.updateChartViewState(a, { zoomStartValue: 10, zoomEndValue: 20 })
    expect(store.charts.find((chart) => chart.id === c)?.viewState?.zoomStartValue).toBe(10)
    expect(store.charts.find((chart) => chart.id === b)?.viewState?.zoomStartValue).toBeUndefined()
    store.updateChartViewState(b, { zoomStartValue: 30, zoomEndValue: 40 })
    expect(store.charts.find((chart) => chart.id === a)?.viewState?.zoomStartValue).toBe(10)
    expect(store.charts.find((chart) => chart.id === a)?.yMin).toBeUndefined()
  })
  it('renderer applies time rules and shared view roundtrips current GUI configuration', async () => {
    const series = useSeriesStore()
    series.runs = [run]
    series.ensureCurveRef({ sourceId: run.sourceId, batch: 0, column: 'y:value' })
    vi.mocked(querySeries).mockResolvedValue({ series: [datum(1)] })
    await series.ensureCurveData([key])
    useCatalogStore().loadedSources = {
      [run.sourceId]: {
        summary: { id: run.sourceId, name: 'A', size: 1 },
        structure: {
          batches: [0],
          batchStarts: { '0': 10 },
          columns: ['y:value'],
          variables: {},
          time_range: { min: 10, max: 11 },
        },
      },
    }
    const charts = useChartStore()
    charts.hydrateWorkspace(view())
    charts.updateChartTitle('p', 'GUI title')
    const option = useChartOptionBuilder(
      () => charts.charts[0]!.curveStyles,
      () => charts.charts[0]!.viewState,
      () => charts.charts[0]!,
    )
    expect((option.value.series as { data: number[][] }[])[0]!.data).toEqual([
      [2, 1],
      [3, 2],
    ])
    expect(usePlotView().buildView().charts[0]!.title).toBe('GUI title')
    series.runs[0]!.time = { origin: 'event', eventTime: 9, offset: 0 }
    expect((option.value.series as { data: number[][] }[])[0]!.data).toEqual([
      [1, 1],
      [2, 2],
    ])
  })
})
