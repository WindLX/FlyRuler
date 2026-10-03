// 模块职责：Graph 的界面外壳 store。实现位于共享 UI 层（packages/fly_ruler/ui），这里只固定
// Graph 自己的栏目清单与 localStorage 前缀，并把常量与类型再导出，使原有调用点（组件与
// 前端测试）无需改动即可继续使用 `useUiStore()`。
//
// localStorage 前缀 `fr-graph` 与迁移前完全一致（主题、左右面板宽度、折叠栏目），升级不掉设置。

import { createUiChromeStore } from '@ui/composables/useUiChrome.ts'

export {
  DEFAULT_LEFT_PANEL_WIDTH,
  DEFAULT_RIGHT_PANEL_WIDTH,
  PANEL_MAX_WIDTH,
  PANEL_MIN_WIDTH,
  clampPanelWidth,
} from '@ui/composables/useUiChrome.ts'
export type {
  DialogPayload,
  DialogState,
  ToastItem,
  UiChromeOptions,
} from '@ui/composables/useUiChrome.ts'

/** 左侧栏可折叠栏目的稳定 id，按自上而下的渲染顺序排列。 */
export type PanelSectionId =
  | 'exposedInputs'
  | 'exposedOutputs'
  | 'subsystems'
  | 'blocks'
  | 'connections'

/** 栏目 id 清单，用于生成缺省的折叠状态。 */
export const PANEL_SECTION_IDS: readonly PanelSectionId[] = [
  'exposedInputs',
  'exposedOutputs',
  'subsystems',
  'blocks',
  'connections',
]

/** 折叠状态在 localStorage 中的键；与共享层按 `fr-graph` 前缀推导出的键保持一致。 */
export const COLLAPSED_SECTIONS_STORAGE_KEY = 'fr-graph-collapsed-sections'

/** Graph 的界面外壳 store 定义，用法与迁移前相同：组件内调用 `useUiStore()`。 */
export const useUiStore = createUiChromeStore<PanelSectionId>({
  id: 'ui',
  storagePrefix: 'fr-graph',
  sectionIds: PANEL_SECTION_IDS,
})
