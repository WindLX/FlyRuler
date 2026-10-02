import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it } from 'vitest'

import { useUiStore } from '@/stores/uiStore'

describe('workspace panel preferences', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
  })

  it.each(['leftPanelOpen', 'rightPanelOpen', 'basketOpen'] as const)(
    'updates only %s after restoring a workspace',
    (panel) => {
      const store = useUiStore()
      store.hydrateWorkspace({
        leftPanelOpen: false,
        rightPanelOpen: false,
        basketOpen: false,
      })

      store.setPanelState(panel, true)

      expect({
        leftPanelOpen: store.leftPanelOpen,
        rightPanelOpen: store.rightPanelOpen,
        basketOpen: store.basketOpen,
      }).toEqual({
        leftPanelOpen: panel === 'leftPanelOpen',
        rightPanelOpen: panel === 'rightPanelOpen',
        basketOpen: panel === 'basketOpen',
      })
    },
  )

  it('restores the three preferences and their defaults without changing the basket', () => {
    const store = useUiStore()
    store.hydrateWorkspace({ rightPanelOpen: true, basketOpen: false })

    expect(store.leftPanelOpen).toBe(true)
    expect(store.rightPanelOpen).toBe(true)
    expect(store.basketOpen).toBe(false)
    store.setPanelState('rightPanelOpen', false)
    expect(store.basketOpen).toBe(false)
  })

  it('ignores a legacy docking preference when restoring the basket switch', () => {
    const legacySnapshot = { basketOpen: false, basketDockExpanded: true }
    const store = useUiStore()

    store.hydrateWorkspace(legacySnapshot)

    expect(store.basketOpen).toBe(false)
    expect(store.leftPanelOpen).toBe(true)
    expect(store.rightPanelOpen).toBe(false)
  })
})
