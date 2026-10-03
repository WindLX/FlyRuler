<script setup lang="ts">
/**
 * 工作区工具条：装配在共享顶栏右侧的图表操作组。
 *
 * 顶栏本身（品牌、刷新、面板开合、主题、语言）由共享 UI 层负责，
 * 这里只放工作区特有操作：新建图表、多图同步、查询时间窗与模板。
 */
import { computed, onMounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { Check, Link2, MoveHorizontal, Plus, Save, Trash2 } from 'lucide-vue-next'

import { BaseButton, BaseSelect } from '@ui'
import { useCatalogStore } from '@/stores/catalogStore'
import { useChartStore } from '@/stores/chartStore'
import { useSeriesStore } from '@/stores/seriesStore'
import { useTemplateStore } from '@/stores/templateStore'
import { useUiStore } from '@/stores/uiStore'
import { requestRemoveTemplate } from '@/utils/dialog'

const catalog = useCatalogStore()
const charts = useChartStore()
const series = useSeriesStore()
const templates = useTemplateStore()
const ui = useUiStore()
const { t } = useI18n()

const templateName = ref('')
const start = ref(0)
const end = ref(100)

/** 当前数据源的时间范围。 */
const activeRange = computed(() => catalog.activeTimeRange)

/** 模板下拉的当前值；空串表示未选择。 */
const selectedTemplate = computed({
  get: () => templates.selectedSlug,
  set: (value: string) => {
    templates.selectedSlug = value
  },
})

watch(
  activeRange,
  (range) => {
    if (!series.queryWindow) {
      start.value = range.min
      end.value = range.max
    }
  },
  { immediate: true },
)

watch(
  () => series.queryWindow,
  (window) => {
    if (window) {
      start.value = window.start
      end.value = window.end
    }
  },
  { immediate: true },
)

onMounted(() => {
  void refreshTemplates()
})

/** 重新拉取模板列表；失败时以提示告知，不阻塞界面。 */
async function refreshTemplates(): Promise<void> {
  try {
    await templates.refresh()
  } catch (cause) {
    ui.pushToast({
      title: t('errors.loadTemplate'),
      description: cause instanceof Error ? cause.message : undefined,
      tone: 'warning',
    })
  }
}

/**
 * 把工具栏里的时间窗应用到所有联动图表。
 *
 * 同时更新曲线查询时间窗，使曲线数据与图表缩放保持一致。
 */
function applyWindow(): void {
  series.setQueryWindow({ start: Number(start.value), end: Number(end.value) })
  for (const chart of charts.charts) {
    if (chart.linked !== false) {
      charts.updateChartViewState(chart.id, {
        zoomStartValue: Number(start.value),
        zoomEndValue: Number(end.value),
      })
    }
  }
  ui.pushToast({
    title: t('toolbar.windowUpdatedTitle'),
    description: t('toolbar.windowUpdatedDescription', { start: start.value, end: end.value }),
    tone: 'info',
  })
}

/** 应用选中的模板。 */
async function applySelectedTemplate(): Promise<void> {
  try {
    const name = await templates.apply()
    ui.pushToast({
      title: t('toolbar.templateAppliedTitle'),
      description: t('toolbar.templateAppliedDescription', { name }),
      tone: 'success',
    })
  } catch (cause) {
    ui.pushToast({
      title: t('errors.loadTemplate'),
      description: cause instanceof Error ? cause.message : undefined,
      tone: 'danger',
    })
  }
}

/** 把当前视图保存为具名模板。 */
async function saveCurrentTemplate(): Promise<void> {
  const name = templateName.value
  if (!name.trim()) return
  try {
    const summary = await templates.save(name)
    templateName.value = ''
    ui.pushToast({
      title: t('toolbar.templateSavedTitle'),
      description: t('toolbar.templateSavedDescription', { name: summary.name }),
      tone: 'success',
    })
  } catch (cause) {
    ui.pushToast({
      title: t('plot.operationFailed'),
      description: cause instanceof Error ? cause.message : undefined,
      tone: 'danger',
    })
  }
}

/** 请求删除选中的模板（在确认对话框里真正执行）。 */
function removeSelectedTemplate(): void {
  if (!templates.selectedSlug) return
  requestRemoveTemplate(ui, templates.selectedSlug, templates.selectedName())
}
</script>

<template>
  <div class="toolbar-group">
    <span class="toolbar-inline-label">
      <MoveHorizontal :size="13" />
    </span>
    <input
      v-model.number="start"
      type="number"
      step="0.1"
      class="mono w-20 rounded border border-(--border-color) bg-(--card-bg) px-1.5 py-0.5 text-[11px] text-(--text-primary) outline-none focus:border-(--accent)"
      :title="t('plot.zoomStartValue')"
    />
    <span class="text-(--text-muted)">-</span>
    <input
      v-model.number="end"
      type="number"
      step="0.1"
      class="mono w-20 rounded border border-(--border-color) bg-(--card-bg) px-1.5 py-0.5 text-[11px] text-(--text-primary) outline-none focus:border-(--accent)"
      :title="t('plot.zoomEndValue')"
    />
    <BaseButton size="xs" tone="ghost" :title="t('common.apply')" @click="applyWindow">
      <Check :size="12" />
    </BaseButton>
  </div>

  <div class="toolbar-group">
    <BaseButton
      size="xs"
      :tone="charts.syncCharts ? 'primary' : 'ghost'"
      :title="charts.syncCharts ? t('chart.linked') : t('chart.unlinked')"
      @click="charts.setSyncCharts(!charts.syncCharts)"
    >
      <Link2 :size="12" />
    </BaseButton>
  </div>

  <div class="toolbar-group">
    <BaseSelect v-model="selectedTemplate" :label="t('toolbar.templates')">
      <option value="">{{ t('toolbar.templateNone') }}</option>
      <option v-for="item in templates.templates" :key="item.slug" :value="item.slug">
        {{ item.name }}
      </option>
    </BaseSelect>
    <BaseButton
      size="xs"
      tone="ghost"
      :disabled="!templates.selectedSlug"
      :title="t('common.apply')"
      @click="applySelectedTemplate"
    >
      <Check :size="12" />
    </BaseButton>
    <input
      v-model="templateName"
      type="text"
      class="w-28 rounded border border-(--border-color) bg-(--card-bg) px-1.5 py-0.5 text-[11px] text-(--text-primary) outline-none placeholder:text-(--text-disabled) focus:border-(--accent)"
      :placeholder="t('toolbar.templateNamePlaceholder')"
    />
    <BaseButton
      size="xs"
      tone="ghost"
      :disabled="!templateName.trim()"
      :title="t('toolbar.saveTemplate')"
      @click="saveCurrentTemplate"
    >
      <Save :size="12" />
    </BaseButton>
    <BaseButton
      size="xs"
      tone="ghost"
      :disabled="!templates.selectedSlug"
      :title="t('toolbar.deleteTemplate')"
      @click="removeSelectedTemplate"
    >
      <Trash2 :size="12" />
    </BaseButton>
  </div>

  <BaseButton size="xs" tone="primary" @click="charts.addChart()">
    <Plus :size="12" />
    {{ t('common.newChart') }}
  </BaseButton>
</template>
