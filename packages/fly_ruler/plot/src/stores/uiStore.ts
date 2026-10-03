/**
 * 界面 store：由共享 UI 层的 `createUiChromeStore` 生成，承载主题、左右面板开合与宽度、
 * 检查器分区折叠状态、全局对话框与浮层提示。
 *
 * 持久化键前缀为 `fr-plot`（`fr-plot-theme`、`fr-plot-left-panel-width`、
 * `fr-plot-right-panel-width`、`fr-plot-collapsed-sections`），与 Graph 的 `fr-graph-*` 互不影响。
 */
import { createUiChromeStore } from '@ui/composables/useUiChrome.ts'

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
  storagePrefix: 'fr-plot',
  sectionIds: PANEL_SECTION_IDS,
  defaultRightPanelOpen: true,
  defaultLeftPanelWidth: 280,
  defaultRightPanelWidth: 320,
})
