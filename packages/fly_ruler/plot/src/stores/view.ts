import { defineStore } from 'pinia'
import { ref, watch } from 'vue'
import { description, exportPython, checked } from '@/api'
import type { Description, PanelConfig, Range } from '@/types'
import { viewRange } from '@/axes'
export const useView = defineStore('view', () => {
  const data = ref<Description | null>(null)
  const selectedPanel = ref(''),
    selectedCurve = ref(''),
    error = ref(''),
    notice = ref('')
  const ranges = ref<Record<string, Range>>({})
  const exact = ref<{ curve: string; index: number; x: number; y: number } | null>(null)
  let sampleRequest = 0
  watch(
    selectedCurve,
    () => {
      sampleRequest++
      exact.value = null
    },
    { flush: 'sync' },
  )
  async function load() {
    try {
      data.value = await description()
      selectedPanel.value = data.value.presentation.panels[0]?.id ?? ''
    } catch (e) {
      error.value = String(e)
    }
  }
  function zoom(panel: PanelConfig, range: Range) {
    if (!data.value) return
    for (const target of data.value.presentation.panels) {
      if (target.id === panel.id || (panel.x_link && target.x_link === panel.x_link))
        ranges.value[target.id] = range
    }
  }
  function setXLimit(panel: PanelConfig, edge: 'min' | 'max', value: number | null) {
    panel[edge === 'min' ? 'x_min' : 'x_max'] = value
    if (panel.x_min === null && panel.x_max === null) {
      zoom(panel, null)
      return
    }
    zoom(panel, viewRange(panel, data.value!.curves, null))
  }
  function move(curve: string, panelId: string) {
    if (!data.value) return
    for (const panel of data.value.presentation.panels)
      panel.curves = panel.curves.filter((id) => id !== curve)
    data.value.presentation.panels.find((panel) => panel.id === panelId)?.curves.push(curve)
    selectedPanel.value = panelId
  }
  function addPanel() {
    if (!data.value) return ''
    const prototype = data.value.presentation.panels[0]
    if (!prototype) return ''
    let n = 1
    while (data.value.presentation.panels.some((panel) => panel.id === `panel-${n}`)) n++
    const id = `panel-${n}`
    data.value.presentation.panels.push({ ...prototype, id, title: id, curves: [], x_link: null })
    selectedPanel.value = id
    return id
  }
  function split(curve: string) {
    const id = addPanel()
    if (id) move(curve, id)
  }
  function merge(from: string, to: string) {
    const source = data.value?.presentation.panels.find((panel) => panel.id === from)
    if (!source || from === to) return
    for (const id of [...source.curves]) move(id, to)
    delete ranges.value[from]
    if (data.value)
      data.value.presentation.panels = data.value.presentation.panels.filter(
        (panel) => panel.id !== from,
      )
    selectedPanel.value = to
  }
  function reorder(id: string, delta: number) {
    const panels = data.value?.presentation.panels
    if (!panels) return
    const i = panels.findIndex((panel) => panel.id === id),
      j = i + delta
    if (i < 0 || j < 0 || j >= panels.length) return
    const [panel] = panels.splice(i, 1)
    panels.splice(j, 0, panel!)
  }
  function reorderCurve(panelId: string, id: string, delta: number) {
    const curves = data.value?.presentation.panels.find((panel) => panel.id === panelId)?.curves
    if (!curves) return
    const i = curves.indexOf(id),
      j = i + delta
    if (i < 0 || j < 0 || j >= curves.length) return
    const [curve] = curves.splice(i, 1)
    curves.splice(j, 0, curve!)
  }
  async function sample(id: string, x: number, y: number) {
    const request = ++sampleRequest
    exact.value = null
    try {
      const result: { index: number; x: number; y: number } = await (
        await checked(
          await fetch(
            `/api/series?${new URLSearchParams({ id, exact: '1', x: String(x), y: String(y) })}`,
          ),
        )
      ).json()
      if (request === sampleRequest && selectedCurve.value === id)
        exact.value = { ...result, curve: id }
    } catch (e) {
      if (request === sampleRequest && selectedCurve.value === id) error.value = String(e)
    }
  }
  async function download(includeZoom: boolean) {
    if (!data.value) return
    try {
      const presentation = JSON.parse(
        JSON.stringify(data.value.presentation),
      ) as typeof data.value.presentation
      if (includeZoom)
        for (const panel of presentation.panels) {
          const range = ranges.value[panel.id]
          if (range) [panel.x_min, panel.x_max] = range
        }
      const blob = await exportPython(presentation),
        url = URL.createObjectURL(blob),
        a = document.createElement('a')
      a.href = url
      a.download = 'appearance.py'
      a.click()
      URL.revokeObjectURL(url)
    } catch (e) {
      error.value = String(e)
    }
  }
  return {
    data,
    selectedPanel,
    selectedCurve,
    error,
    notice,
    ranges,
    exact,
    load,
    zoom,
    setXLimit,
    move,
    addPanel,
    split,
    merge,
    reorder,
    reorderCurve,
    sample,
    download,
  }
})
