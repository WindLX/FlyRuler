// 模块职责：保存界面级状态（主题、左右面板的开合与宽度、浮层提示、对话框），并把
// 需要跨会话保留的部分写入 localStorage。

import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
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

/** 左侧栏可折叠栏目的稳定 id，与 `SystemOverviewPanel` 的渲染顺序一致。 */
export type PanelSectionId =
  | 'exposedInputs'
  | 'exposedOutputs'
  | 'subsystems'
  | 'blocks'
  | 'connections'

/** 左侧栏全部可折叠栏目，按自上而下的渲染顺序排列。 */
export const PANEL_SECTION_IDS: readonly PanelSectionId[] = [
  'exposedInputs',
  'exposedOutputs',
  'subsystems',
  'blocks',
  'connections',
]

/** 左侧栏折叠状态的 localStorage 键。 */
export const COLLAPSED_SECTIONS_STORAGE_KEY = 'fr-graph-collapsed-sections'

/**
 * 读取持久化的折叠状态；键缺失或内容损坏时按“全部展开”处理。
 *
 * @returns 每个栏目 id 对应的折叠布尔值。
 */
function storedCollapsedSections(): Record<PanelSectionId, boolean> {
  const collapsed = Object.fromEntries(PANEL_SECTION_IDS.map((id) => [id, false])) as Record<
    PanelSectionId,
    boolean
  >
  const raw = localStorage.getItem(COLLAPSED_SECTIONS_STORAGE_KEY)
  if (!raw) return collapsed
  try {
    const parsed = JSON.parse(raw) as Record<string, unknown>
    for (const id of PANEL_SECTION_IDS) {
      if (parsed[id] === true) collapsed[id] = true
    }
  } catch {
    // 存档不是合法 JSON 时退回全展开，下一次写入即覆盖。
  }
  return collapsed
}

/**
 * 生成一份全展开或全收起的折叠状态。
 *
 * @param collapsed 所有栏目统一取用的折叠值。
 * @returns 新的折叠状态对象。
 */
function uniformSections(collapsed: boolean): Record<PanelSectionId, boolean> {
  return Object.fromEntries(PANEL_SECTION_IDS.map((id) => [id, collapsed])) as Record<
    PanelSectionId,
    boolean
  >
}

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
 * 界面状态 store：主题、左右面板的开合与宽度、左侧栏折叠状态、浮层提示队列与对话框。
 *
 * 主题优先取 `fr-graph-theme`，否则跟随系统 `prefers-color-scheme`；面板宽度取
 * `fr-graph-left-panel-width` / `fr-graph-right-panel-width` 并夹到允许区间；
 * 左侧栏折叠状态取 `fr-graph-collapsed-sections`，缺省全部展开。提示在 4 秒后自动消失。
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
  const collapsedSections = ref<Record<PanelSectionId, boolean>>(storedCollapsedSections())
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

  function persistCollapsedSections() {
    localStorage.setItem(COLLAPSED_SECTIONS_STORAGE_KEY, JSON.stringify(collapsedSections.value))
  }

  /**
   * 查询某个左侧栏栏目是否处于折叠状态。
   *
   * @param id 栏目 id。
   * @returns 折叠时为 `true`。
   */
  function isSectionCollapsed(id: PanelSectionId): boolean {
    return collapsedSections.value[id] === true
  }

  /**
   * 折叠/展开一个左侧栏栏目并持久化。
   *
   * @param id 栏目 id。
   */
  function toggleSection(id: PanelSectionId) {
    collapsedSections.value = {
      ...collapsedSections.value,
      [id]: !collapsedSections.value[id],
    }
    persistCollapsedSections()
  }

  /**
   * 显式设置一个栏目的折叠状态并持久化。
   *
   * @param id 栏目 id。
   * @param collapsed 是否折叠。
   */
  function setSectionCollapsed(id: PanelSectionId, collapsed: boolean) {
    if (collapsedSections.value[id] === collapsed) return
    collapsedSections.value = { ...collapsedSections.value, [id]: collapsed }
    persistCollapsedSections()
  }

  /** 展开左侧栏全部栏目并持久化。 */
  function expandAllSections() {
    collapsedSections.value = uniformSections(false)
    persistCollapsedSections()
  }

  /** 收起左侧栏全部栏目并持久化。 */
  function collapseAllSections() {
    collapsedSections.value = uniformSections(true)
    persistCollapsedSections()
  }

  /** 是否存在已折叠的栏目，供“展开全部/收起全部”按钮切换文案。 */
  const hasCollapsedSections = computed(() =>
    PANEL_SECTION_IDS.some((id) => collapsedSections.value[id] === true),
  )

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
    collapsedSections,
    hasCollapsedSections,
    setTheme,
    toggleTheme,
    setLeftPanelWidth,
    setRightPanelWidth,
    isSectionCollapsed,
    toggleSection,
    setSectionCollapsed,
    expandAllSections,
    collapseAllSections,
    pushToast,
    removeToast,
    openDialog,
    closeDialog,
  }
})
