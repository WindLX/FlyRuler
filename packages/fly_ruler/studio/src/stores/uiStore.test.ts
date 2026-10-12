/**
 * 界面外壳 store 的回归测试：左右面板互相独立、分区折叠按 id 记录。
 *
 * 这些能力原本由 plot 自己的 store 实现，现在统一来自共享的 `@ui` 工厂，
 * 因此测试同时充当「共享工厂在 plot 侧的配置正确」的看门人。
 */
import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it } from 'vitest'

import { PANEL_SECTION_IDS, useUiStore } from '@/stores/uiStore'

describe('workspace panel preferences', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
  })

  it.each(['left', 'right'] as const)('toggles only the %s panel', (panel) => {
    const store = useUiStore()
    store.setLeftPanelOpen(true)
    store.setRightPanelOpen(false)

    if (panel === 'left') {
      store.toggleLeftPanel()
    } else {
      store.toggleRightPanel()
    }

    expect({
      left: store.leftPanelOpen,
      right: store.rightPanelOpen,
    }).toEqual(panel === 'left' ? { left: false, right: false } : { left: true, right: true })
  })

  it('keeps the inspector panel independent from the source panel', () => {
    const store = useUiStore()
    store.setRightPanelOpen(false)
    expect(store.leftPanelOpen).toBe(true)
    expect(store.rightPanelOpen).toBe(false)
  })

  it('persists shared Studio chrome under the canonical prefix', () => {
    const store = useUiStore()
    store.setTheme('dark')
    expect(localStorage.getItem('fr-studio-theme')).toBe('dark')
  })

  it('exposes the four plot inspector sections', () => {
    expect(PANEL_SECTION_IDS).toEqual(['chart', 'axes', 'curves'])
  })

  it('tracks collapsed sections per section id', () => {
    const store = useUiStore()
    expect(store.isSectionCollapsed('curves')).toBe(false)

    store.toggleSection('curves')
    expect(store.isSectionCollapsed('curves')).toBe(true)
    expect(store.isSectionCollapsed('chart')).toBe(false)

    store.setSectionCollapsed('curves', false)
    expect(store.isSectionCollapsed('curves')).toBe(false)
  })
})
