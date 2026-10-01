import { defineStore } from 'pinia'
import { ref } from 'vue'

import type { DialogRequest, ThemeMode, ToastMessage, WorkspacePreferences } from '@/types'

export const useUiStore = defineStore('ui', () => {
  const theme = ref<ThemeMode>('light')
  const leftPanelOpen = ref(true)
  const rightPanelOpen = ref(false)
  const basketOpen = ref(true)
  const dialog = ref<DialogRequest>({
    open: false,
    title: '',
    description: '',
  })
  const toasts = ref<ToastMessage[]>([])

  function setTheme(nextTheme: ThemeMode) {
    theme.value = nextTheme
  }

  function toggleTheme() {
    theme.value = theme.value === 'dark' ? 'light' : 'dark'
  }

  function setPanelState(
    panel: 'leftPanelOpen' | 'rightPanelOpen' | 'basketOpen' | 'basketDockExpanded',
    value: boolean,
  ) {
    if (panel === 'leftPanelOpen') {
      leftPanelOpen.value = value
    } else if (panel === 'rightPanelOpen') {
      rightPanelOpen.value = value
    } else {
      basketOpen.value = value
    }
  }

  function openDialog(nextDialog: Omit<DialogRequest, 'open'>) {
    dialog.value = {
      open: true,
      ...nextDialog,
    }
  }

  function closeDialog() {
    dialog.value = {
      open: false,
      title: '',
      description: '',
    }
  }

  function pushToast(toast: Omit<ToastMessage, 'id'>) {
    const id = `${Date.now()}-${Math.random().toString(36).slice(2, 8)}`
    toasts.value = [...toasts.value, { id, ...toast }]
    window.setTimeout(() => {
      dismissToast(id)
    }, 3200)
  }

  function dismissToast(id: string) {
    toasts.value = toasts.value.filter((toast) => toast.id !== id)
  }

  function hydrateWorkspace(preferences: Partial<WorkspacePreferences> & { theme?: ThemeMode }) {
    theme.value = preferences.theme ?? 'light'
    leftPanelOpen.value = preferences.leftPanelOpen ?? true
    rightPanelOpen.value = preferences.rightPanelOpen ?? false
    basketOpen.value = preferences.basketOpen ?? true
  }

  return {
    theme,
    leftPanelOpen,
    rightPanelOpen,
    basketOpen,
    dialog,
    toasts,
    setTheme,
    toggleTheme,
    setPanelState,
    openDialog,
    closeDialog,
    pushToast,
    dismissToast,
    hydrateWorkspace,
  }
})
