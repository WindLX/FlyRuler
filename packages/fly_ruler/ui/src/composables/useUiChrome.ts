// 本文件职责：生成左右两侧工具界面共用的「界面外壳」Pinia store——主题、左右面板的开合
// 与宽度、可折叠栏目、浮层提示与对话框，并把需要跨会话保留的部分写入 localStorage。
//
// Graph 与 Plot 各自调用本工厂得到自己的 store 实例：栏目 id 与 localStorage 前缀由调用方
// 传入，因此两端的偏好互不干扰，实现只有一份。

import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import type { ThemeMode } from '../utils/theme.ts'
import { preferredTheme } from '../utils/theme.ts'

/** 侧面板允许的最小宽度，单位为像素。 */
export const PANEL_MIN_WIDTH = 240
/** 侧面板允许的最大宽度，单位为像素。 */
export const PANEL_MAX_WIDTH = 520
/** 左面板的缺省宽度，单位为像素。 */
export const DEFAULT_LEFT_PANEL_WIDTH = 300
/** 右面板的缺省宽度，单位为像素。 */
export const DEFAULT_RIGHT_PANEL_WIDTH = 320

/** 一条浮层提示；`tone` 决定配色，由 `BaseToastRegion` 呈现。 */
export interface ToastItem {
  /** 提示唯一 id，用于去重与关闭。 */
  id: string
  /** 提示标题，必填。 */
  title: string
  /** 补充说明，可省略。 */
  description?: string
  /** 语气，对应成功、信息、警告或危险配色。 */
  tone: 'info' | 'success' | 'warning' | 'danger'
}

/** 通用对话框载荷；`kind` 决定对话框形态，其余字段由该形态自行约定。 */
export interface DialogPayload {
  /** 对话框种类标识。 */
  kind: string
  /** 其余形态相关字段。 */
  [key: string]: unknown
}

/** 对话框状态。 */
export interface DialogState {
  /** 是否打开。 */
  open: boolean
  /** 对话框种类标识，关闭时为空串。 */
  kind: string
  /** 形态相关载荷，关闭时为 `null`。 */
  payload: DialogPayload | null
}

/** 生成界面外壳 store 所需的参数。 */
export interface UiChromeOptions<S extends string> {
  /** store id，缺省 `chrome`；同一应用内多个实例时才需要显式区分。 */
  id?: string
  /** localStorage 键前缀，例如 `fr-graph`。 */
  storagePrefix: string
  /** 可折叠栏目的稳定 id，按自上而下的渲染顺序给出。 */
  sectionIds: readonly S[]
  /** 左面板缺省宽度，缺省 `DEFAULT_LEFT_PANEL_WIDTH`。 */
  defaultLeftPanelWidth?: number
  /** 右面板缺省宽度，缺省 `DEFAULT_RIGHT_PANEL_WIDTH`。 */
  defaultRightPanelWidth?: number
  /** 左面板初始是否展开，缺省 `true`。 */
  defaultLeftPanelOpen?: boolean
  /** 右面板初始是否展开，缺省 `true`。 */
  defaultRightPanelOpen?: boolean
  /** 浮层提示的自动消失毫秒数，缺省 4000。 */
  toastDurationMs?: number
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

/**
 * 生成一份全展开或全收起的栏目折叠状态。
 *
 * @param sectionIds 栏目 id 清单。
 * @param collapsed 所有栏目统一取用的折叠值。
 * @returns 新的折叠状态对象。
 */
function uniformSections<S extends string>(
  sectionIds: readonly S[],
  collapsed: boolean,
): Record<S, boolean> {
  return Object.fromEntries(sectionIds.map((id) => [id, collapsed])) as Record<S, boolean>
}

/**
 * 生成界面外壳 store。
 *
 * @param options 前缀、栏目 id 与缺省宽度。
 * @returns 可直接由 `useXxxStore()` 使用的 Pinia store 定义。
 */
export function createUiChromeStore<S extends string>(options: UiChromeOptions<S>) {
  const {
    storagePrefix,
    sectionIds,
    defaultLeftPanelWidth = DEFAULT_LEFT_PANEL_WIDTH,
    defaultRightPanelWidth = DEFAULT_RIGHT_PANEL_WIDTH,
    defaultLeftPanelOpen = true,
    defaultRightPanelOpen = true,
    toastDurationMs = 4000,
  } = options

  const themeKey = `${storagePrefix}-theme`
  const leftWidthKey = `${storagePrefix}-left-panel-width`
  const rightWidthKey = `${storagePrefix}-right-panel-width`
  const sectionsKey = `${storagePrefix}-collapsed-sections`

  /**
   * 读取持久化的折叠状态；键缺失或内容损坏时按「全部展开」处理。
   *
   * @returns 每个栏目 id 对应的折叠布尔值。
   */
  function storedCollapsedSections(): Record<S, boolean> {
    const collapsed = uniformSections(sectionIds, false)
    const raw = localStorage.getItem(sectionsKey)
    if (!raw) return collapsed
    try {
      const parsed = JSON.parse(raw) as Record<string, unknown>
      for (const id of sectionIds) {
        if (parsed[id] === true) collapsed[id] = true
      }
    } catch {
      // 存档不是合法 JSON 时退回全展开，下一次写入即覆盖。
    }
    return collapsed
  }

  function storedPanelWidth(key: string, defaultWidth: number): number {
    const stored = Number(localStorage.getItem(key))
    return Number.isFinite(stored) && stored > 0 ? clampPanelWidth(stored) : defaultWidth
  }

  /** 浮层提示 id 的自增计数器，保证同一次会话内不重复。 */
  let toastId = 0

  return defineStore(options.id ?? 'chrome', () => {
    const theme = ref<ThemeMode>('light')
    const leftPanelOpen = ref(defaultLeftPanelOpen)
    const rightPanelOpen = ref(defaultRightPanelOpen)
    const leftPanelWidth = ref(storedPanelWidth(leftWidthKey, defaultLeftPanelWidth))
    const rightPanelWidth = ref(storedPanelWidth(rightWidthKey, defaultRightPanelWidth))
    const collapsedSections = ref<Record<S, boolean>>(storedCollapsedSections())
    const toasts = ref<ToastItem[]>([])
    const dialog = ref<DialogState>({ open: false, kind: '', payload: null })

    const storedTheme = localStorage.getItem(themeKey)
    if (storedTheme === 'dark' || storedTheme === 'light') {
      theme.value = storedTheme
    } else {
      theme.value = preferredTheme()
    }

    function setTheme(next: ThemeMode) {
      theme.value = next
      localStorage.setItem(themeKey, next)
    }

    function toggleTheme() {
      setTheme(theme.value === 'dark' ? 'light' : 'dark')
    }

    function setLeftPanelWidth(width: number, persist = true) {
      leftPanelWidth.value = clampPanelWidth(width)
      if (persist) localStorage.setItem(leftWidthKey, String(leftPanelWidth.value))
    }

    function setRightPanelWidth(width: number, persist = true) {
      rightPanelWidth.value = clampPanelWidth(width)
      if (persist) localStorage.setItem(rightWidthKey, String(rightPanelWidth.value))
    }

    function toggleLeftPanel() {
      leftPanelOpen.value = !leftPanelOpen.value
    }

    function toggleRightPanel() {
      rightPanelOpen.value = !rightPanelOpen.value
    }

    /**
     * 显式设置左面板开合状态（工作区快照恢复时需要确定性写入）。
     *
     * @param open 是否展开。
     */
    function setLeftPanelOpen(open: boolean) {
      leftPanelOpen.value = open
    }

    /**
     * 显式设置右面板开合状态（工作区快照恢复时需要确定性写入）。
     *
     * @param open 是否展开。
     */
    function setRightPanelOpen(open: boolean) {
      rightPanelOpen.value = open
    }

    function persistCollapsedSections() {
      localStorage.setItem(sectionsKey, JSON.stringify(collapsedSections.value))
    }

    /**
     * 查询某个栏目是否处于折叠状态。
     *
     * @param id 栏目 id。
     * @returns 折叠时为 `true`。
     */
    function isSectionCollapsed(id: S): boolean {
      return collapsedSections.value[id] === true
    }

    /**
     * 折叠或展开一个栏目并持久化。
     *
     * @param id 栏目 id。
     */
    function toggleSection(id: S) {
      collapsedSections.value = { ...collapsedSections.value, [id]: !collapsedSections.value[id] }
      persistCollapsedSections()
    }

    /**
     * 显式设置一个栏目的折叠状态并持久化。
     *
     * @param id 栏目 id。
     * @param collapsed 是否折叠。
     */
    function setSectionCollapsed(id: S, collapsed: boolean) {
      if (collapsedSections.value[id] === collapsed) return
      collapsedSections.value = { ...collapsedSections.value, [id]: collapsed }
      persistCollapsedSections()
    }

    /** 展开全部栏目并持久化。 */
    function expandAllSections() {
      collapsedSections.value = uniformSections(sectionIds, false)
      persistCollapsedSections()
    }

    /** 收起全部栏目并持久化。 */
    function collapseAllSections() {
      collapsedSections.value = uniformSections(sectionIds, true)
      persistCollapsedSections()
    }

    /** 是否存在已折叠的栏目，供「展开全部/收起全部」按钮切换文案。 */
    const hasCollapsedSections = computed(() =>
      sectionIds.some((id) => collapsedSections.value[id] === true),
    )

    /**
     * 推入一条浮层提示，`toastDurationMs` 后自动消失。
     *
     * @param item 提示内容，id 由内部生成。
     * @returns 新提示的 id。
     */
    function pushToast(item: Omit<ToastItem, 'id'>): string {
      const id = `toast_${++toastId}`
      toasts.value.push({ id, ...item })
      setTimeout(() => {
        toasts.value = toasts.value.filter((toast: ToastItem) => toast.id !== id)
      }, toastDurationMs)
      return id
    }

    /**
     * 关闭一条浮层提示。
     *
     * @param id 提示 id。
     */
    function removeToast(id: string) {
      toasts.value = toasts.value.filter((toast: ToastItem) => toast.id !== id)
    }

    /**
     * 打开对话框。
     *
     * @param kind 对话框种类标识。
     * @param payload 形态相关载荷。
     */
    function openDialog(kind: string, payload: DialogPayload) {
      dialog.value = { open: true, kind, payload }
    }

    /** 关闭对话框并清空载荷。 */
    function closeDialog() {
      dialog.value = { open: false, kind: '', payload: null }
    }

    return {
      theme,
      leftPanelOpen,
      rightPanelOpen,
      leftPanelWidth,
      rightPanelWidth,
      collapsedSections,
      hasCollapsedSections,
      toasts,
      dialog,
      setTheme,
      toggleTheme,
      setLeftPanelWidth,
      setRightPanelWidth,
      toggleLeftPanel,
      toggleRightPanel,
      setLeftPanelOpen,
      setRightPanelOpen,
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
}
