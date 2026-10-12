// 模块职责：Graph 的界面外壳 store。实现位于共享 UI 层（packages/fly_ruler/ui），这里只固定
// Graph 自己的栏目清单与 localStorage 前缀，并把常量与类型再导出，使原有调用点（组件与
// 前端测试）无需改动即可继续使用 `useUiStore()`。
//
// Graph 只保留自己的概览分区折叠偏好；主题与左右工作区面板由 Studio 全局 store 持有。

import { createUiChromeStore } from '@ui/composables/useUiChrome.ts'
import { watch } from 'vue'
import { useUiStore as useStudioUiStore } from '@/stores/uiStore'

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

/** Graph 概览分区折叠状态的 localStorage 键。 */
export const COLLAPSED_SECTIONS_STORAGE_KEY = 'fr-graph-collapsed-sections'

/** Graph 局部视图偏好 store；共享主题仍通过全局 Studio store 同步。 */
const useGraphViewPrefs = createUiChromeStore<PanelSectionId>({
  id: 'graphViewPrefs',
  storagePrefix: 'fr-graph',
  sectionIds: PANEL_SECTION_IDS,
})

export function useUiStore() {
  const graph = useGraphViewPrefs()
  const studio = useStudioUiStore()
  watch(
    () => studio.theme,
    (theme) => graph.setTheme(theme),
    { immediate: true },
  )
  watch(
    () => graph.theme,
    (theme) => studio.setTheme(theme),
  )
  return graph
}
