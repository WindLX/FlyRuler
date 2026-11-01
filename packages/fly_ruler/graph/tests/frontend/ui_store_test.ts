import { assert, test } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'
import {
  COLLAPSED_SECTIONS_STORAGE_KEY,
  DEFAULT_LEFT_PANEL_WIDTH,
  DEFAULT_RIGHT_PANEL_WIDTH,
  PANEL_SECTION_IDS,
  useUiStore,
} from '../../src/stores/uiStore.ts'

test('uiStore clamps and restores persisted panel widths', () => {
  localStorage.setItem('fr-graph-theme', 'light')
  localStorage.removeItem('fr-graph-left-panel-width')
  localStorage.removeItem('fr-graph-right-panel-width')

  setActivePinia(createPinia())
  const initial = useUiStore()
  assert.deepEqual(initial.leftPanelWidth, DEFAULT_LEFT_PANEL_WIDTH)
  assert.deepEqual(initial.rightPanelWidth, DEFAULT_RIGHT_PANEL_WIDTH)

  initial.setLeftPanelWidth(100)
  initial.setRightPanelWidth(900)
  assert.deepEqual(initial.leftPanelWidth, 240)
  assert.deepEqual(initial.rightPanelWidth, 520)

  setActivePinia(createPinia())
  const restored = useUiStore()
  assert.deepEqual(restored.leftPanelWidth, 240)
  assert.deepEqual(restored.rightPanelWidth, 520)

  localStorage.removeItem('fr-graph-left-panel-width')
  localStorage.removeItem('fr-graph-right-panel-width')
  localStorage.removeItem('fr-graph-theme')
})

test('uiStore remembers collapsed overview sections across reloads', () => {
  localStorage.removeItem(COLLAPSED_SECTIONS_STORAGE_KEY)

  setActivePinia(createPinia())
  const initial = useUiStore()
  assert.deepEqual(initial.hasCollapsedSections, false)
  for (const id of PANEL_SECTION_IDS) {
    assert.deepEqual(initial.isSectionCollapsed(id), false)
  }

  initial.toggleSection('connections')
  assert.deepEqual(initial.isSectionCollapsed('connections'), true)
  assert.deepEqual(initial.hasCollapsedSections, true)

  initial.collapseAllSections()
  for (const id of PANEL_SECTION_IDS) {
    assert.deepEqual(initial.isSectionCollapsed(id), true)
  }

  initial.expandAllSections()
  assert.deepEqual(initial.hasCollapsedSections, false)

  initial.setSectionCollapsed('blocks', true)
  initial.setSectionCollapsed('exposedInputs', false)
  assert.deepEqual(initial.isSectionCollapsed('blocks'), true)

  // 折叠状态必须同步落到 localStorage，重建 pinia 后直接读回。
  setActivePinia(createPinia())
  const restored = useUiStore()
  assert.deepEqual(restored.isSectionCollapsed('blocks'), true)
  assert.deepEqual(restored.isSectionCollapsed('exposedInputs'), false)
  assert.deepEqual(restored.isSectionCollapsed('connections'), false)
  assert.deepEqual(restored.hasCollapsedSections, true)

  localStorage.removeItem(COLLAPSED_SECTIONS_STORAGE_KEY)
})
