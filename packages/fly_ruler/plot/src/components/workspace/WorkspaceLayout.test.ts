/**
 * 数据源面板的交互回归测试，固定新的工作流：
 * 新建图表 → 选中图表 → 在左侧数据源卡里展开变量 → 点击变量即加入选中图表。
 *
 * 旧流程（勾选数据源行即隐式建图）已废弃，因此这里同时断言「未选中图表时不建图」。
 */
import { createPinia, setActivePinia } from 'pinia'
import { flushPromises, mount } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { i18n } from '@/i18n'
import { useCatalogStore } from '@/stores/catalogStore'
import { useChartStore } from '@/stores/chartStore'
import { useSeriesStore } from '@/stores/seriesStore'
import { useUiStore } from '@/stores/uiStore'
import SourceLibraryPanel from './SourceLibraryPanel.vue'

/** 测试用数据结构：两个批次、一个状态列、一个输出列。 */
const structure = {
  batches: [0, 1],
  batchStarts: { '0': 10, '1': 20 },
  time_range: { min: 10, max: 30 },
  variables: {},
  columns: ['batch', 'time', 'y:position', 'y:velocity'],
}

vi.mock('@/api/client', async (importOriginal) => {
  const actual = await importOriginal<typeof import('@/api/client')>()
  return {
    ...actual,
    getSourceStructure: vi.fn(async () => structure),
    resolveArtifact: vi.fn(async () => ({ status: 'unlinked', warnings: [] })),
    getArtifactPorts: vi.fn(async () => ({ ports: [], columns: {} })),
  }
})

/** 挂载数据源面板（含 i18n 与已激活的 Pinia）。 */
function mountPanel() {
  return mount(SourceLibraryPanel, { global: { plugins: [i18n] } })
}

/**
 * 在已展开的数据源卡里找某个列的叶子按钮。
 *
 * @param wrapper 待查询的组件包装器。
 * @param column 完整列名，例如 `y:position`。
 * @returns 命中该列的按钮包装器；不存在时返回 undefined。
 */
function leafOf(wrapper: ReturnType<typeof mountPanel>, column: string) {
  return wrapper
    .findAll('[data-testid="variable-leaf"]')
    .find((node) => node.attributes('data-column') === column)
}

describe('source library workflow', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    // 展开状态存在 localStorage 里，测试之间必须清空，否则第二次挂载会把卡片折叠起来。
    localStorage.clear()
    useCatalogStore().catalog = [
      { id: 'a/run.parquet', name: 'Flight A', size: 10 },
      { id: 'b/run.parquet', name: 'Flight B', size: 10 },
    ]
  })

  it('guides the user to create a chart before adding curves', async () => {
    const wrapper = mountPanel()
    expect(wrapper.find('[data-testid="need-chart"]').exists()).toBe(true)

    await wrapper.get('[data-testid="source-toggle"]').trigger('click')
    await flushPromises()

    const leaf = leafOf(wrapper, 'y:position')
    expect(leaf).toBeDefined()
    await leaf!.trigger('click')

    expect(useChartStore().charts).toHaveLength(0)
    expect(useSeriesStore().warnings.length).toBeGreaterThan(0)
    wrapper.unmount()
  })

  it('adds a clicked variable to the selected chart', async () => {
    const wrapper = mountPanel()
    await wrapper.get('[data-testid="source-toggle"]').trigger('click')
    await flushPromises()

    const charts = useChartStore()
    charts.addChart()
    expect(charts.selectionCount).toBe(1)

    await leafOf(wrapper, 'y:position')!.trigger('click')

    expect(charts.charts[0]!.curveStyles).toHaveLength(1)
    expect(useSeriesStore().runs).toHaveLength(1)
    expect(useUiStore().toasts.length).toBe(1)
    wrapper.unmount()
  })

  it('adds the same variable to every selected chart', async () => {
    const wrapper = mountPanel()
    await wrapper.get('[data-testid="source-toggle"]').trigger('click')
    await flushPromises()

    const charts = useChartStore()
    charts.addChart()
    charts.addChart()
    charts.selectChart(charts.charts[0]!.id)
    charts.selectChart(charts.charts[1]!.id, { additive: true })
    expect(charts.selectionCount).toBe(2)

    await leafOf(wrapper, 'y:velocity')!.trigger('click')

    expect(charts.charts[0]!.curveStyles).toHaveLength(1)
    expect(charts.charts[1]!.curveStyles).toHaveLength(1)
    wrapper.unmount()
  })

  it('filters sources by name, path and column, and reports an empty search', async () => {
    const wrapper = mountPanel()
    expect(wrapper.findAll('[data-testid="source-card"]')).toHaveLength(2)

    await wrapper.get('[data-testid="source-search"]').setValue('Flight B')
    expect(wrapper.findAll('[data-testid="source-card"]')).toHaveLength(1)

    await wrapper.get('[data-testid="source-search"]').setValue('no-result')
    expect(wrapper.find('[data-testid="source-empty"]').exists()).toBe(true)

    await wrapper.get('[data-testid="source-search"]').setValue('a/')
    expect(wrapper.findAll('[data-testid="source-card"]')).toHaveLength(1)

    // 列名命中依赖结构：展开一次数据源卡，让结构落进 store 后再按列搜索。
    await wrapper.get('[data-testid="source-search"]').setValue('')
    await wrapper.get('[data-testid="source-toggle"]').trigger('click')
    await flushPromises()
    await wrapper.get('[data-testid="source-search"]').setValue('y:velocity')
    expect(wrapper.findAll('[data-testid="source-card"]')).toHaveLength(1)
    wrapper.unmount()
  })
})
