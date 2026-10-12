import { createPinia, setActivePinia } from 'pinia'
import { flushPromises, mount } from '@vue/test-utils'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { i18n } from '@/i18n'
import type { DataSourceSummary, FileStructure, PlotView } from '@/types'
import { useCatalogStore } from '@/stores/catalogStore'
import { useSeriesStore } from '@/stores/seriesStore'
import { useStudioStore } from '@/stores/studioStore'
import { createCurveKey } from '@/utils/workspace'
import StudioPlotDocument from './StudioPlotDocument.vue'

const { getCatalog, getSourceStructure, getArtifactPorts, resolveArtifact } = vi.hoisted(() => ({
  getCatalog: vi.fn(),
  getSourceStructure: vi.fn(),
  getArtifactPorts: vi.fn(),
  resolveArtifact: vi.fn(),
}))

vi.mock('@/api/client', () => ({
  getCatalog,
  getSourceStructure,
  getArtifactPorts,
  resolveArtifact,
}))

const sourceId = 'stable-source-id'
const curveKey = createCurveKey(sourceId, 0, 'y:value')
const source: DataSourceSummary = { id: sourceId, name: 'run.parquet', size: 20 }
const structure: FileStructure = {
  batches: [0],
  batchStarts: { '0': 0 },
  columns: ['y:value'],
  variables: {},
  time_range: { min: 0, max: 10 },
}
const savedView: PlotView = {
  version: 1,
  runs: [
    { sourceId, batch: 0, name: 'Run', color: '#38BDF8', time: { origin: 'start', offset: 0 } },
  ],
  charts: [
    {
      id: 'saved-chart',
      title: 'Saved chart',
      x: 0,
      y: 0,
      w: 12,
      h: 4,
      curveStyles: [
        {
          curveKey,
          alias: 'Saved curve',
          color: '#38BDF8',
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

describe('plot document catalog changes', () => {
  let wrapper: ReturnType<typeof mount> | undefined
  let pinia: ReturnType<typeof createPinia>
  let currentCatalog: DataSourceSummary[]

  beforeEach(() => {
    pinia = createPinia()
    setActivePinia(pinia)
    currentCatalog = [source]
    getCatalog.mockImplementation(async () => currentCatalog)
    getSourceStructure.mockResolvedValue(structure)
    getArtifactPorts.mockResolvedValue({ ports: [], columns: {} })
    resolveArtifact.mockResolvedValue({ status: 'unlinked' })
  })

  afterEach(() => {
    wrapper?.unmount()
    wrapper = undefined
    vi.resetAllMocks()
  })

  it('keeps a saved plot visible when its source disappears and rehydrates it when that ID returns', async () => {
    const studio = useStudioStore()
    studio.documents.push({
      id: 'plot-doc',
      title: 'Plot',
      kind: 'plot',
      view: savedView,
      dirty: false,
    })
    wrapper = mount(StudioPlotDocument, {
      props: { documentId: 'plot-doc' },
      global: { plugins: [pinia, i18n], stubs: { ChartCanvas: true, WorkspaceToolbar: true } },
    })
    await flushPromises()

    const catalog = useCatalogStore()
    const series = useSeriesStore()
    expect(catalog.loadedSources[sourceId]?.summary.id).toBe(sourceId)
    expect(wrapper.find('[role="status"]').exists()).toBe(false)
    series.curveCache = {
      stale: {
        key: curveKey,
        sourceId,
        batch: 0,
        column: 'y:value',
        points: [[0, 1]],
      },
    }

    currentCatalog = []
    studio.changedSourceIds = [sourceId]
    studio.catalogRevision++
    await flushPromises()

    expect(getSourceStructure).toHaveBeenCalledTimes(1)
    expect(catalog.loadedSources[sourceId]).toBeUndefined()
    expect(series.curveCache).toEqual({})
    expect(wrapper.find('[role="status"]').text()).toContain(sourceId)
    expect(studio.documents.find((doc) => doc.id === 'plot-doc')).toMatchObject({
      kind: 'plot',
      view: savedView,
    })

    currentCatalog = [source]
    studio.catalogRevision++
    await flushPromises()

    expect(getSourceStructure).toHaveBeenCalledTimes(3)
    expect(catalog.loadedSources[sourceId]?.summary.id).toBe(sourceId)
    expect(wrapper.find('[role="status"]').exists()).toBe(false)
    expect(useSeriesStore().registry[curveKey]).toBeDefined()
    expect(useStudioStore().documents.find((doc) => doc.id === 'plot-doc')).toMatchObject({
      kind: 'plot',
      view: savedView,
    })
  })
})
