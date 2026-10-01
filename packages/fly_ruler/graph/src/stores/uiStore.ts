// 模块职责：保存界面级状态（主题、左右面板的开合与宽度、浮层提示、对话框），并把
// 需要跨会话保留的部分写入 localStorage。

import { defineStore } from 'pinia'
import { ref } from 'vue'
import type { DialogPayload, ThemeMode, ToastItem } from '@/types'

/** 浮层提示 id 的自增计数器，保证同一次会话内不重复。 */
let toastId = 0

/** 侧面板允许的最小宽度，单位为像素。 */
export const PANEL_MIN_WIDTH = 240
/** 侧面板允许的最大宽度，单位为像素。 */
export const PANEL_MAX_WIDTH = 520
/** 左面板的缺省宽度，单位为像素。 */
export const DEFAULT_LEFT_PANEL_WIDTH = 300
/** 右面板的缺省宽度，单位为像素。 */
export const DEFAULT_RIGHT_PANEL_WIDTH = 320

/**
 * 把面板宽度夹到允许区间并取整。
 *
 * @param width 期望宽度，可为任意实数。
 * @returns 落在 `PANEL_MIN_WIDTH` 与 `PANEL_MAX_WIDTH` 之间的整数宽度。
 */
export function clampPanelWidth(width: number): number {
  return Math.min(PANEL_MAX_WIDTH, Math.max(PANEL_MIN_WIDTH, Math.round(width)))
}

function storedPanelWidth(key: string, defaultWidth: number): number {
  const stored = Number(localStorage.getItem(key))
  return Number.isFinite(stored) && stored > 0 ? clampPanelWidth(stored) : defaultWidth
}

/**
 * 界面状态 store：主题、左右面板的开合与宽度、浮层提示队列与对话框。
 *
 * 主题优先取 `fr-graph-theme`，否则跟随系统 `prefers-color-scheme`；面板宽度取
 * `fr-graph-left-panel-width` / `fr-graph-right-panel-width` 并夹到允许区间。
 * 提示在 4 秒后自动消失。
 */
export const useUiStore = defineStore('ui', () => {
  const theme = ref<ThemeMode>('light')
  const leftPanelOpen = ref(true)
  const rightPanelOpen = ref(true)
  const leftPanelWidth = ref(
    storedPanelWidth('fr-graph-left-panel-width', DEFAULT_LEFT_PANEL_WIDTH),
  )
  const rightPanelWidth = ref(
    storedPanelWidth('fr-graph-right-panel-width', DEFAULT_RIGHT_PANEL_WIDTH),
  )
  const toasts = ref<ToastItem[]>([])
  const dialog = ref<{
    open: boolean
    kind: string
    payload: DialogPayload | null
  }>({ open: false, kind: '', payload: null })

  const storedTheme = localStorage.getItem('fr-graph-theme')
  const mediaEnvironment = globalThis as typeof globalThis & {
    matchMedia?: (query: string) => { matches: boolean }
  }
  if (storedTheme === 'dark' || storedTheme === 'light') {
    theme.value = storedTheme
  } else if (mediaEnvironment.matchMedia?.('(prefers-color-scheme: dark)').matches) {
    theme.value = 'dark'
  }

  function setTheme(next: ThemeMode) {
    theme.value = next
    localStorage.setItem('fr-graph-theme', next)
  }

  function toggleTheme() {
    setTheme(theme.value === 'dark' ? 'light' : 'dark')
  }

  function setLeftPanelWidth(width: number, persist = true) {
    leftPanelWidth.value = clampPanelWidth(width)
    if (persist) {
      localStorage.setItem('fr-graph-left-panel-width', String(leftPanelWidth.value))
    }
  }

  function setRightPanelWidth(width: number, persist = true) {
    rightPanelWidth.value = clampPanelWidth(width)
    if (persist) {
      localStorage.setItem('fr-graph-right-panel-width', String(rightPanelWidth.value))
    }
  }

  function pushToast(item: Omit<ToastItem, 'id'>) {
    const id = `toast_${++toastId}`
    toasts.value.push({ id, ...item })
    setTimeout(() => {
      toasts.value = toasts.value.filter((toast: ToastItem) => toast.id !== id)
    }, 4000)
  }

  function removeToast(id: string) {
    toasts.value = toasts.value.filter((toast: ToastItem) => toast.id !== id)
  }

  function openDialog(kind: string, payload: DialogPayload) {
    dialog.value = { open: true, kind, payload }
  }

  function closeDialog() {
    dialog.value = { open: false, kind: '', payload: null }
  }

  return {
    theme,
    leftPanelOpen,
    rightPanelOpen,
    leftPanelWidth,
    rightPanelWidth,
    toasts,
    dialog,
    setTheme,
    toggleTheme,
    setLeftPanelWidth,
    setRightPanelWidth,
    pushToast,
    removeToast,
    openDialog,
    closeDialog,
  }
})
