/**
 * 界面 store：主题、左右面板与对比篮的开关、全局对话框和 toast 提示。
 */
import { defineStore } from 'pinia'
import { ref } from 'vue'

import type { DialogRequest, ThemeMode, ToastMessage, WorkspacePreferences } from '@/types'

/**
 * 界面状态容器（Pinia setup store）。
 *
 * state：`theme`、`leftPanelOpen`、`rightPanelOpen`、`basketOpen`、`dialog`、`toasts`。
 */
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

  /** 设置主题。 */
  function setTheme(nextTheme: ThemeMode) {
    theme.value = nextTheme
  }

  /** 在明暗主题之间切换。 */
  function toggleTheme() {
    theme.value = theme.value === 'dark' ? 'light' : 'dark'
  }

  /**
   * 设置面板开合状态。
   *
   * 只有 `leftPanelOpen`/`rightPanelOpen`/`basketOpen` 拥有独立状态，
   * 其余取值（如 `basketDockExpanded`）都会落到 `basketOpen` 分支。
   *
   * @param panel 面板标识。
   * @param value 是否展开。
   */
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

  /** 打开全局对话框，调用方提供标题与描述。 */
  function openDialog(nextDialog: Omit<DialogRequest, 'open'>) {
    dialog.value = {
      open: true,
      ...nextDialog,
    }
  }

  /** 关闭全局对话框并清空内容。 */
  function closeDialog() {
    dialog.value = {
      open: false,
      title: '',
      description: '',
    }
  }

  /** 追加一条 toast 提示，3200ms 后自动消失。 */
  function pushToast(toast: Omit<ToastMessage, 'id'>) {
    const id = `${Date.now()}-${Math.random().toString(36).slice(2, 8)}`
    toasts.value = [...toasts.value, { id, ...toast }]
    window.setTimeout(() => {
      dismissToast(id)
    }, 3200)
  }

  /** 按 id 关闭指定 toast。 */
  function dismissToast(id: string) {
    toasts.value = toasts.value.filter((toast) => toast.id !== id)
  }

  /**
   * 从工作区偏好恢复主题与面板状态，缺省值分别为 `light`/`true`/`false`/`true`。
   */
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
