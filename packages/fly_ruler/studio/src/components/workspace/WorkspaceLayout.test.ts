import { createPinia, setActivePinia } from 'pinia'
import { flushPromises, mount } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { i18n } from '@/i18n'
import { useCatalogStore } from '@/stores/catalogStore'
import { useChartStore } from '@/stores/chartStore'
import { getSourceStructure } from '@/api/client'
import SourceLibraryPanel from './SourceLibraryPanel.vue'
const structure = {
  batches: [0, 1],
  batchStarts: { '0': 0, '1': 0 },
  time_range: { min: 0, max: 5 },
  variables: {},
  columns: ['time', 'batch', 'y:position', 'y:velocity'],
}
vi.mock('@/api/client', async (original) => ({
  ...(await original<typeof import('@/api/client')>()),
  getSourceStructure: vi.fn(async () => structure),
  resolveArtifact: vi.fn(async () => ({ status: 'unlinked', warnings: [] })),
}))
function panel() {
  return mount(SourceLibraryPanel, { global: { plugins: [i18n] } })
}
async function choose(wrapper: ReturnType<typeof panel>, index = 0) {
  await wrapper.findAll('[data-testid="source-toggle"]')[index]!.trigger('click')
  await flushPromises()
  await wrapper.get('[data-testid="variable-search"]').setValue('position')
}
describe('source browser', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    useCatalogStore().catalog = [
      { id: 'a/run.parquet', name: 'Flight A', size: 10 },
      { id: 'b/run.parquet', name: 'Flight B', size: 10 },
    ]
  })
  it('loads batches before adding a search result and creates an initial chart', async () => {
    const wrapper = panel()
    await choose(wrapper)
    await wrapper.get('[data-column="y:position"]').trigger('click')
    expect(useChartStore().charts[0]!.curveStyles[0]!.curveKey).toBe(
      JSON.stringify(['a/run.parquet', 0, 'y:position']),
    )
    wrapper.unmount()
  })
  it('keeps source and variable filters independent and retains selections', async () => {
    const wrapper = panel()
    await choose(wrapper)
    await wrapper.get('[data-column="y:position"]').trigger('click')
    await wrapper.get('[data-testid="source-search"]').setValue('Flight B')
    expect(wrapper.findAll('[data-testid="source-toggle"]')).toHaveLength(1)
    expect(useChartStore().charts[0]!.curveStyles).toHaveLength(1)
    await wrapper.get('[data-testid="source-search"]').setValue('no result')
    expect(wrapper.findAll('[data-testid="source-toggle"]')).toHaveLength(0)
    await wrapper.get('[data-testid="source-search"]').setValue('')
    expect(wrapper.findAll('[data-testid="source-toggle"]')).toHaveLength(2)
    wrapper.unmount()
  })
  it('does not mark a same-name variable in another source or batch selected', async () => {
    const wrapper = panel()
    await choose(wrapper)
    await wrapper.get('[data-column="y:position"]').trigger('click')
    await choose(wrapper, 1)
    expect(wrapper.get('.variable-group').classes().includes('active')).toBe(false)
    await choose(wrapper, 0)
    expect(wrapper.get('.variable-group').classes().includes('active')).toBe(true)
    useCatalogStore().selectedBatchesBySource['a/run.parquet'] = [1]
    await flushPromises()
    expect(wrapper.get('.variable-group').classes().includes('active')).toBe(false)
    wrapper.unmount()
  })
  it('windows a large variable search rather than mounting every card', async () => {
    const catalog = useCatalogStore()
    catalog.loadedSources['a/run.parquet'] = {
      summary: catalog.catalog[0]!,
      structure: {
        ...structure,
        columns: Array.from({ length: 2000 }, (_, i) => `y:variable${i}`),
      },
    }
    catalog.activeSourceId = 'a/run.parquet'
    const wrapper = panel()
    await wrapper.get('[data-testid="variable-search"]').setValue('variable')
    expect(wrapper.findAll('[data-testid="variable-leaf"]').length).toBeLessThan(30)
    wrapper.unmount()
  })
})

it('keeps the last clicked cold source active when an earlier request finishes late', async () => {
  setActivePinia(createPinia())
  useCatalogStore().catalog = [
    { id: 'a.parquet', name: 'A', size: 1 },
    { id: 'b.parquet', name: 'B', size: 1 },
  ]
  let release!: (value: typeof structure) => void
  vi.mocked(getSourceStructure)
    .mockImplementationOnce(
      () =>
        new Promise((resolve) => {
          release = resolve
        }),
    )
    .mockResolvedValueOnce(structure)
  const wrapper = panel()
  await wrapper.findAll('[data-testid="source-toggle"]')[0]!.trigger('click')
  await wrapper.findAll('[data-testid="source-toggle"]')[1]!.trigger('click')
  await flushPromises()
  expect(useCatalogStore().activeSourceId).toBe('b.parquet')
  release(structure)
  await flushPromises()
  expect(useCatalogStore().activeSourceId).toBe('b.parquet')
  wrapper.unmount()
})
