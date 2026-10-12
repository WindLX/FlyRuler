/* eslint-disable vue/one-component-per-file -- GridStack and ChartCard are isolated test doubles. */
import { createPinia, setActivePinia } from 'pinia'
import { flushPromises, mount } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { i18n } from '@/i18n'
import { useChartStore } from '@/stores/chartStore'
import ChartCanvas from './ChartCanvas.vue'

vi.mock('gridstack/dist/vue', async () => {
  const { defineComponent, h } = await import('vue')
  return {
    GridStack: defineComponent({
      props: {
        options: { type: Object, required: true },
        components: { type: Object, required: true },
      },
      setup(props) {
        return () => {
          const options = props.options as {
            children?: { component: string; props: Record<string, unknown> }[]
          }
          const components = props.components as Record<string, ReturnType<typeof defineComponent>>
          return h(
            'div',
            options.children?.map((child) => h(components[child.component]!, child.props)),
          )
        }
      },
    }),
  }
})

vi.mock('./ChartCard.vue', async () => {
  const { defineComponent, h } = await import('vue')
  return {
    default: defineComponent({
      props: { chartId: { type: String, required: true } },
      emits: ['fullscreen'],
      setup(props, { emit }) {
        return () =>
          h(
            'button',
            { 'data-testid': 'chart-fullscreen', onClick: () => emit('fullscreen', props.chartId) },
            'fullscreen',
          )
      },
    }),
  }
})

describe('GridStack chart fullscreen action', () => {
  beforeEach(() => setActivePinia(createPinia()))

  it('forwards the card action to the shared fullscreen overlay and exits on request', async () => {
    useChartStore().addChart()
    const wrapper = mount(ChartCanvas, { global: { plugins: [i18n] } })
    await wrapper.get('[data-testid="chart-fullscreen"]').trigger('click')
    await flushPromises()

    expect(document.body.querySelector('[role="dialog"]')).not.toBeNull()
    const exit = Array.from(document.body.querySelectorAll('button')).find(
      (button) =>
        button.textContent?.includes('退出全屏') || button.textContent?.includes('Exit fullscreen'),
    )
    expect(exit).toBeDefined()
    exit?.click()
    await flushPromises()
    expect(document.body.querySelector('[role="dialog"]')).toBeNull()
    wrapper.unmount()
  })
})
