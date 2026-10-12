/**
 * 界面 store：由共享 UI 层的 `createUiChromeStore` 生成，承载主题、左右面板开合与宽度、
 * 检查器分区折叠状态、全局对话框与浮层提示。
 *
 * Studio 全局外壳偏好使用 `fr-studio` 前缀，Plot 与 Graph 工作区共享同一主题和左右栏状态。
 */
import { createUiChromeStore } from '@ui/composables/useUiChrome.ts'

if (typeof localStorage !== 'undefined') {
  for (const suffix of ['theme', 'left-panel-width', 'right-panel-width', 'collapsed-sections']) {
    const currentKey = `fr-studio-${suffix}`
    const previousKey = `fr-plot-${suffix}`
    if (localStorage.getItem(currentKey) === null) {
      const previousValue = localStorage.getItem(previousKey)
      if (previousValue !== null) localStorage.setItem(currentKey, previousValue)
    }
  }
}

/** 检查器右侧面板的四个分区，顺序即渲染顺序。 */
export const PANEL_SECTION_IDS = ['chart', 'axes', 'curves'] as const

/** 检查器分区 id。 */
export type PanelSectionId = (typeof PANEL_SECTION_IDS)[number]

/**
 * 界面状态容器（Pinia setup store）。
 *
 * state：`theme`、`leftPanelOpen`/`rightPanelOpen`、左右面板宽度、`collapsedSections`、
 * `toasts`、`dialog`。
 */
export const useUiStore = createUiChromeStore<PanelSectionId>({
  id: 'ui',
  storagePrefix: 'fr-studio',
  sectionIds: PANEL_SECTION_IDS,
  defaultRightPanelOpen: true,
  defaultLeftPanelWidth: 280,
  defaultRightPanelWidth: 320,
})
