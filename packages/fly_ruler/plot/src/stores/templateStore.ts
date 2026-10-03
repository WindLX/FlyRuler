/**
 * 模板 store：服务端具名落盘的工作区视图模板的列表、应用、保存与删除。
 *
 * 模板只保存视图（图表、曲线样式、主题与面板状态），不保存数据源绑定，
 * 因此应用模板后仍以当前目录里的数据源为准。
 */
import { defineStore } from 'pinia'
import { ref } from 'vue'

import { deleteTemplate, getTemplate, getTemplates, saveTemplate } from '@/api/client'
import { translate } from '@/i18n'
import { usePlotView } from '@/composables/usePlotView'
import type { PlotView, TemplateSummary } from '@/types'

/**
 * 模板状态容器（Pinia setup store）。
 *
 * state：`templates` 模板列表、`selectedSlug` 当前选中的模板键、`loading` 请求状态。
 */
export const useTemplateStore = defineStore('template', () => {
  const templates = ref<TemplateSummary[]>([])
  const selectedSlug = ref('')
  const loading = ref(false)

  /** 当前选中模板的展示名；未选中时为空串。 */
  function selectedName(): string {
    return templates.value.find((item) => item.slug === selectedSlug.value)?.name ?? ''
  }

  /**
   * 重新拉取模板列表。
   *
   * @throws 透传请求错误，由调用方决定提示文案。
   */
  async function refresh(): Promise<void> {
    loading.value = true
    try {
      templates.value = await getTemplates()
    } finally {
      loading.value = false
    }
  }

  /**
   * 应用一个模板：读取其视图并落到当前界面。
   *
   * @param slug 模板键；缺省时使用当前选中的模板。
   * @returns 被应用模板的展示名。
   * @throws 未选择模板或读取失败时透传错误。
   */
  async function apply(slug = selectedSlug.value): Promise<string> {
    if (!slug) {
      throw new Error(translate('toolbar.templatePlaceholder'))
    }
    const record = await getTemplate(slug)
    const { applyView } = usePlotView()
    await applyView({ view: record.view, warnings: [] })
    selectedSlug.value = slug
    return record.name
  }

  /**
   * 把当前视图保存为具名模板。
   *
   * @param name 模板展示名。
   * @returns 保存后的模板摘要。
   * @throws 名称为空或保存失败时透传错误。
   */
  async function save(name: string): Promise<TemplateSummary> {
    const trimmed = name.trim()
    if (!trimmed) {
      throw new Error(translate('toolbar.templateNamePlaceholder'))
    }
    const { buildView } = usePlotView()
    const view: PlotView = buildView()
    const summary = await saveTemplate(trimmed, view)
    await refresh()
    selectedSlug.value = summary.slug
    return summary
  }

  /**
   * 删除一个模板并刷新列表。
   *
   * @param slug 模板键。
   */
  async function remove(slug: string): Promise<void> {
    await deleteTemplate(slug)
    await refresh()
    if (selectedSlug.value === slug) {
      selectedSlug.value = ''
    }
  }

  return { templates, selectedSlug, loading, selectedName, refresh, apply, save, remove }
})
