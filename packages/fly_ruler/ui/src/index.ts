// 模块职责：共享 UI 层的唯一入口。Graph 与 Plot 都通过 `@ui` 别名从这里取用，
// 具体组件路径不对消费方暴露。
//
// 样式不在这里导出：消费方在自己的入口 CSS 里用相对路径 `@import` 引入
// `ui/src/tokens.css` 与 `ui/src/ui.css`（见包内 README 说明）。

export { default as AppTopBar } from './components/AppTopBar.vue'
export { default as BaseButton } from './components/BaseButton.vue'
export { default as BaseCombobox } from './components/BaseCombobox.vue'
export { default as BaseDialog } from './components/BaseDialog.vue'
export { default as BaseEmptyState } from './components/BaseEmptyState.vue'
export { default as BaseSelect } from './components/BaseSelect.vue'
export { default as BaseToastRegion } from './components/BaseToastRegion.vue'
export { default as MetaCard } from './components/MetaCard.vue'
export { default as PanelResizeHandle } from './components/PanelResizeHandle.vue'
export { default as PanelSection } from './components/PanelSection.vue'

export {
  DEFAULT_LEFT_PANEL_WIDTH,
  DEFAULT_RIGHT_PANEL_WIDTH,
  PANEL_MAX_WIDTH,
  PANEL_MIN_WIDTH,
  clampPanelWidth,
  createUiChromeStore,
} from './composables/useUiChrome.ts'
export type {
  DialogPayload,
  DialogState,
  ToastItem,
  UiChromeOptions,
} from './composables/useUiChrome.ts'

export {
  HIGHLIGHT_PRIMARY,
  HIGHLIGHT_RELATED,
  NODE_HIGHLIGHT_PRIMARY,
  NODE_HIGHLIGHT_RELATED,
  highlightClass,
  nodeHighlightClass,
} from './utils/highlight.ts'

export { applyTheme, preferredTheme } from './utils/theme.ts'
export type { ThemeMode } from './utils/theme.ts'

export {
  formatIrValue,
  formatPayloadRef,
  isComplexIrValue,
  isExternalPayloadRef,
  previewDefaultValue,
} from './utils/payload.ts'
export type { ExternalPayloadRef } from './utils/payload.ts'

export type { AppTopBarLabels, AppTopBarLocale, MetaChip, ToastLabels } from './types.ts'
