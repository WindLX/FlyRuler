import { createPinia, setActivePinia } from 'pinia'
import { flushPromises, mount } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { i18n } from '@/i18n'
import { useCatalogStore } from '@/stores/catalogStore'
import { useStudioStore } from '@/stores/studioStore'
import { getCatalog } from '@/api/client'
import StudioSourceAdapter from './StudioSourceAdapter.vue'

vi.mock('@/api/client', async (importOriginal) => ({
  ...(await importOriginal<typeof import('@/api/client')>()),
  getCatalog: vi.fn(async () => [{ id: 'source-a', name: 'Flight A', size: 12 }]),
  getSourceStructure: vi.fn(async () => ({
    batches: [0],
    batchStarts: { 0: 0 },
    columns: ['y:position'],
    variables: {},
    time_range: { min: 0, max: 1 },
  })),
}))

vi.mock('./SourceLibraryPanel.vue', async () => {
  const { defineComponent, h } = await import('vue')
  const { useCatalogStore } = await import('@/stores/catalogStore')
  return {
    default: defineComponent({
      setup() {
        const catalog = useCatalogStore()
        return () => h('div', { 'data-testid': 'injected-catalog-id' }, catalog.$id)
      },
    }),
  }
})

describe('plot source adapter document scope', () => {
  it('preserves each page’s active source when its resource panel remounts', async () => {
    vi.mocked(getCatalog).mockResolvedValue([
      { id: 'source-a', name: 'Flight A', size: 12 },
      { id: 'source-b', name: 'Flight B', size: 12 },
    ])
    const studio = useStudioStore()
    const first = useCatalogStore('page-a')
    await first.loadCatalog()
    await first.setActiveSource('source-a')
    studio.selectedSourceDocumentId = 'page-b'
    studio.selectedSourceId = 'source-b'
    const options = { global: { plugins: [i18n] } }
    const secondPanel = mount(StudioSourceAdapter, { props: { documentId: 'page-b' }, ...options })
    await flushPromises()
    expect(useCatalogStore('page-b').activeSourceId).toBe('source-b')
    secondPanel.unmount()
    const firstPanel = mount(StudioSourceAdapter, { props: { documentId: 'page-a' }, ...options })
    await flushPromises()
    expect(first.activeSourceId).toBe('source-a')
    firstPanel.unmount()
    vi.mocked(getCatalog).mockResolvedValue([{ id: 'source-a', name: 'Flight A', size: 12 }])
  })

  beforeEach(() => setActivePinia(createPinia()))

  it('loads into the explicit Plot document catalog while providing the same scope to its child', async () => {
    const wrapper = mount(StudioSourceAdapter, {
      props: { documentId: 'plot-document-a' },
      global: { plugins: [i18n] },
    })
    await flushPromises()

    expect(wrapper.get('[data-testid="injected-catalog-id"]').text()).toBe(
      'catalog:plot-document-a',
    )
    expect(useCatalogStore('plot-document-a').catalog.map((source) => source.id)).toEqual([
      'source-a',
    ])
    expect(useCatalogStore('studio:default').catalog).toEqual([])
    wrapper.unmount()
  })
})
