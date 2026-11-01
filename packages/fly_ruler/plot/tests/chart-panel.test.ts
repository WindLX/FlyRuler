import { afterEach, describe, expect, it, vi } from 'vitest'
import { mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import VChart from 'vue-echarts'
import ChartPanel from '../src/components/ChartPanel.vue'
import { useView } from '../src/stores/view'
import type { PanelConfig } from '../src/types'

vi.mock('../src/api', () => ({ series: vi.fn(async () => []) }))
vi.mock('vue-echarts', async () => {
  const { defineComponent } = await import('vue')
  return {
    default: defineComponent({
      props: { option: { type: Object, required: true } },
      emits: ['legendselectchanged', 'datazoom'],
      template: '<div />',
    }),
  }
})
const wrappers: ReturnType<typeof mount>[] = []
afterEach(() => wrappers.splice(0).forEach((wrapper) => wrapper.unmount()))

function setup(limits: Partial<PanelConfig> = {}) {
  setActivePinia(createPinia())
  const store = useView()
  const panel: PanelConfig = {
    id: 'one',
    curves: ['a', 'b'],
    title: '',
    x_label: '',
    y_label: '',
    right_label: '',
    x_link: 'time',
    legend: true,
    height: 340,
    x_min: null,
    x_max: null,
    y_min: null,
    y_max: null,
    right_min: null,
    right_max: null,
    x_scale: 'linear',
    y_scale: 'linear',
    ...limits,
  }
  const style = {
    label: 'Same',
    color: '#123456',
    width: 2,
    line: 'solid' as const,
    marker: false,
    step: null,
    visible: true,
    axis: 'left' as const,
  }
  store.data = {
    version: 1,
    encoding: 'float64-le-xy',
    curves: {
      a: { points: 2, xmin: 0, xmax: 1, positive_xmin: 1, positive_xmax: 1 },
      b: { points: 2, xmin: 0, xmax: 1, positive_xmin: 1, positive_xmax: 1 },
    },
    presentation: { columns: 1, curves: { a: { ...style }, b: { ...style } }, panels: [panel] },
  }
  const wrapper = mount(ChartPanel, {
    props: { panel: store.data.presentation.panels[0]! },
  })
  wrappers.push(wrapper)
  return { store, wrapper, chart: wrapper.findComponent(VChart) }
}

describe('curve identity and horizontal domain', () => {
  it('keeps duplicate labels independent in the legend', async () => {
    const { store, chart } = setup()
    expect(chart.props('option')).toMatchObject({
      legend: { selected: { a: true, b: true } },
      series: [
        { id: 'a', name: 'a' },
        { id: 'b', name: 'b' },
      ],
    })
    chart.vm.$emit('legendselectchanged', { selected: { a: false, b: true } })
    expect(store.data!.presentation.curves.a!.visible).toBe(false)
    expect(store.data!.presentation.curves.b!.visible).toBe(true)
    chart.vm.$emit('legendselectchanged', { selected: { a: true, b: true } })
    expect(store.data!.presentation.curves.a!.visible).toBe(true)
  })

  it('extends the actual axis domain and uses it for zoom percentages', () => {
    const { store, chart } = setup({ x_min: -5, x_max: 5 })
    expect(chart.props('option')).toMatchObject({ xAxis: { min: -5, max: 5 } })
    chart.vm.$emit('datazoom', { start: 25, end: 75 })
    expect(store.ranges.one).toEqual([-2.5, 2.5])
  })

  it('preserves a linked viewport outside this panel’s data', async () => {
    const { store, chart } = setup()
    store.zoom(store.data!.presentation.panels[0]!, [5, 10])
    await chart.vm.$nextTick()
    expect(chart.props('option')).toMatchObject({
      xAxis: { min: 0, max: 10 },
      dataZoom: [{ startValue: 5, endValue: 10 }, {}],
    })
  })
  it('manual limits replace an earlier zoom and propagate to linked panels', async () => {
    const { store, chart } = setup()
    const panel = store.data!.presentation.panels[0]!
    store.data!.presentation.panels.push({ ...panel, id: 'two', curves: [] })
    store.zoom(panel, [0.2, 0.8])
    store.setXLimit(panel, 'min', -5)
    store.setXLimit(panel, 'max', 5)
    await chart.vm.$nextTick()
    expect(store.ranges).toEqual({ one: [-5, 5], two: [-5, 5] })
    expect(chart.props('option')).toMatchObject({ dataZoom: [{ startValue: -5, endValue: 5 }, {}] })
    store.setXLimit(panel, 'min', null)
    store.setXLimit(panel, 'max', null)
    expect(store.ranges).toEqual({ one: null, two: null })
  })
  it('explains invalid logarithmic limits instead of rendering a misleading axis', () => {
    const { wrapper } = setup({ x_scale: 'log', x_min: 0 })
    expect(wrapper.find('[role="alert"]').text()).toContain('大于零')
    expect(wrapper.findComponent(VChart).exists()).toBe(false)
  })
  it('explains logarithmic panels without any positive samples', async () => {
    const { store, wrapper } = setup({ x_scale: 'log' })
    for (const curve of Object.values(store.data!.curves)) {
      curve.positive_xmin = null
      curve.positive_xmax = null
    }
    await wrapper.vm.$nextTick()
    expect(wrapper.find('[role="alert"]').text()).toContain('没有横轴为正')
    expect(wrapper.findComponent(VChart).exists()).toBe(false)
  })
})
