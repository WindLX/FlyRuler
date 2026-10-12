/* eslint-disable vue/one-component-per-file -- each harness component needs its own document provide scope in this mount test. */
import { createPinia, setActivePinia } from 'pinia'
import { defineComponent, h, provide } from 'vue'
import { flushPromises, mount } from '@vue/test-utils'
import { beforeEach, describe, expect, it } from 'vitest'
import { i18n } from '@/i18n'
import { documentContextKey } from '@/composables/documentContext'
import { useSystemStore } from '@/modelgraph/stores/systemStore'
import type { SystemData } from '@/modelgraph/types'
import FlowCanvas from './FlowCanvas.vue'

function system(name: string): SystemData {
  return {
    schema: 'fly-ruler.system-ir',
    name,
    blocks: {},
    connections: [],
    system_inputs: [],
    system_outputs: [],
    resources: {},
    subsystems: [],
  }
}

describe('model document VueFlow isolation', () => {
  beforeEach(() => setActivePinia(createPinia()))

  it('mounts two independent FlowCanvas and graph store instances in one app', async () => {
    const graphStores: ReturnType<typeof useSystemStore>[] = []
    const GraphStoreProbe = defineComponent({
      setup() {
        graphStores.push(useSystemStore())
        return () => null
      },
    })
    const documentCanvas = (documentId: string) =>
      defineComponent({
        setup() {
          provide(documentContextKey, documentId)
          return () => h('div', [h(GraphStoreProbe), h(FlowCanvas)])
        },
      })
    const App = defineComponent({
      setup: () => () =>
        h('div', [h(documentCanvas('left-model')), h(documentCanvas('right-model'))]),
    })
    const wrapper = mount(App, { global: { plugins: [i18n] } })
    await flushPromises()

    const flows = wrapper.findAll('[data-flow-id]')
    expect(flows).toHaveLength(2)
    expect(flows.map((flow) => flow.attributes('data-flow-id'))).toEqual([
      'studio-model-flow:left-model',
      'studio-model-flow:right-model',
    ])
    expect(graphStores.map((store) => store.$id)).toEqual([
      'graphSystem:left-model',
      'graphSystem:right-model',
    ])
    expect(graphStores[0]).not.toBe(graphStores[1])
    graphStores[0]!.system = system('Left')
    graphStores[1]!.system = system('Right')
    expect(graphStores.map((store) => store.system?.name)).toEqual(['Left', 'Right'])
    wrapper.unmount()
  })
})
