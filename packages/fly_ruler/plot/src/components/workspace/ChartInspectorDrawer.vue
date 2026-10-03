<script setup lang="ts">
/**
 * 图表检查器：以分区方式编辑选中图表的元信息与曲线样式，并提供脚本与导出。
 *
 * 分区折叠状态由应用级 UI store 持久化（`fr-plot-collapsed-sections`），
 * 与 Graph 的检查器保持一致的分区手感。
 */
import { computed } from 'vue'
import { SlidersHorizontal } from 'lucide-vue-next'
import { useI18n } from 'vue-i18n'

import { BaseEmptyState, PanelSection } from '@ui'
import CurveEditor from '../inspector/CurveEditor.vue'
import ScriptSection from '../inspector/ScriptSection.vue'
import ExportSection from '../inspector/ExportSection.vue'

import { useChartStore } from '@/stores/chartStore'
import { useUiStore } from '@/stores/uiStore'
import type { ChartModel } from '@/types'

const chartStore = useChartStore()
const uiStore = useUiStore()
const { t } = useI18n()

const chart = computed<ChartModel | null>(() => chartStore.selectedChart)
const curveCount = computed(() => chart.value?.curveStyles.length ?? 0)

/**
 * 写入图表自身的面板字段（标题、轴标签、数值轴范围、联动与图例开关）。
 *
 * @param patch 需要合并的字段。
 */
function setPanel(patch: Partial<Omit<ChartModel, 'id' | 'curveStyles'>>): void {
  if (chart.value) {
    chartStore.updatePanel(chart.value.id, patch)
  }
}

/**
 * 写入缩放视图状态（时间窗起点与终点）。
 *
 * @param field 目标字段。
 * @param value 数值；空字符串按未设置处理。
 */
function setZoom(field: 'zoomStartValue' | 'zoomEndValue', value: string): void {
  if (!chart.value) return
  chartStore.updateChartViewState(chart.value.id, {
    [field]: value === '' ? undefined : Number(value),
  })
}

/**
 * 读取数值输入框的值。
 *
 * @param event 输入事件。
 * @returns 输入框中的原始字符串。
 */
function readValue(event: Event): string {
  return (event.target as HTMLInputElement).value
}
</script>

<template>
  <aside
    class="flex h-full min-h-0 flex-col overflow-hidden rounded-md border border-(--border-color) bg-(--panel-bg)"
  >
    <div
      class="flex shrink-0 items-center gap-1.5 border-b border-(--border-color) bg-(--card-bg-soft) px-2.5 py-2"
    >
      <SlidersHorizontal class="text-(--accent)" :size="14" />
      <h2 class="text-[11px] font-semibold text-(--text-primary)">{{ t('inspector.title') }}</h2>
      <span v-if="chart" class="rounded bg-(--accent-soft) px-1 py-px text-[10px] text-(--accent)">
        {{ chart.title }}
      </span>
    </div>

    <BaseEmptyState
      v-if="!chart"
      :title="t('inspector.emptyTitle')"
      :description="t('inspector.emptyDescription')"
    >
      <template #icon>
        <SlidersHorizontal class="text-(--text-muted)" :size="20" />
      </template>
    </BaseEmptyState>

    <div v-else class="min-h-0 flex-1 overflow-y-auto">
      <PanelSection
        section-id="chart"
        :title="t('inspector.sectionChart')"
        :collapsed="uiStore.isSectionCollapsed('chart')"
        @toggle="uiStore.toggleSection('chart')"
      >
        <div class="space-y-2">
          <label class="block">
            <span class="tool-label">{{ t('inspector.chartTitle') }}</span>
            <input
              :value="chart.title"
              class="mt-0.5 h-6 w-full rounded border border-(--border-color) bg-(--card-bg) px-1.5 text-[11px] text-(--text-primary) outline-none focus:border-(--accent)"
              @input="setPanel({ title: readValue($event) })"
            />
          </label>

          <div class="flex flex-wrap gap-3 text-[11px] text-(--text-secondary)">
            <label class="flex items-center gap-1.5">
              <input
                type="checkbox"
                :checked="chart.linked !== false"
                @change="setPanel({ linked: ($event.target as HTMLInputElement).checked })"
              />
              {{ t('plot.linkTime') }}
            </label>
            <label class="flex items-center gap-1.5">
              <input
                type="checkbox"
                :checked="chart.legend !== false"
                @change="setPanel({ legend: ($event.target as HTMLInputElement).checked })"
              />
              {{ t('plot.legend') }}
            </label>
          </div>

          <div class="grid grid-cols-2 gap-2">
            <label v-for="field in ['xLabel', 'yLabel'] as const" :key="field" class="block">
              <span class="tool-label">{{ t(`plot.${field}`) }}</span>
              <input
                :value="chart[field]"
                class="mt-0.5 h-6 w-full rounded border border-(--border-color) bg-(--card-bg) px-1.5 text-[11px] text-(--text-primary) outline-none focus:border-(--accent)"
                @input="setPanel({ [field]: readValue($event) })"
              />
            </label>
          </div>

          <div class="grid grid-cols-2 gap-2">
            <label v-for="field in ['yMin', 'yMax'] as const" :key="field" class="block">
              <span class="tool-label">{{ t(`plot.${field}`) }}</span>
              <input
                :value="chart[field]"
                type="number"
                class="mt-0.5 h-6 w-full rounded border border-(--border-color) bg-(--card-bg) px-1.5 text-[11px] text-(--text-primary) outline-none focus:border-(--accent)"
                @change="setPanel({ [field]: Number(readValue($event)) })"
              />
            </label>
          </div>

          <div class="grid grid-cols-2 gap-2">
            <label class="block">
              <span class="tool-label">{{ t('plot.zoomStartValue') }}</span>
              <input
                :value="chart.viewState?.zoomStartValue"
                type="number"
                class="mt-0.5 h-6 w-full rounded border border-(--border-color) bg-(--card-bg) px-1.5 text-[11px] text-(--text-primary) outline-none focus:border-(--accent)"
                @change="setZoom('zoomStartValue', readValue($event))"
              />
            </label>
            <label class="block">
              <span class="tool-label">{{ t('plot.zoomEndValue') }}</span>
              <input
                :value="chart.viewState?.zoomEndValue"
                type="number"
                class="mt-0.5 h-6 w-full rounded border border-(--border-color) bg-(--card-bg) px-1.5 text-[11px] text-(--text-primary) outline-none focus:border-(--accent)"
                @change="setZoom('zoomEndValue', readValue($event))"
              />
            </label>
          </div>
        </div>
      </PanelSection>

      <PanelSection
        section-id="curves"
        :title="t('inspector.sectionCurves')"
        :count="curveCount"
        :collapsed="uiStore.isSectionCollapsed('curves')"
        @toggle="uiStore.toggleSection('curves')"
      >
        <div
          v-if="curveCount === 0"
          class="rounded border border-dashed border-(--border-color) p-2 text-center text-[11px] text-(--text-muted)"
        >
          {{ t('inspector.curveListEmpty') }}
        </div>
        <div v-else class="space-y-1.5">
          <CurveEditor
            v-for="style in chart.curveStyles"
            :key="style.curveKey"
            :chart-id="chart.id"
            :style="style"
          />
        </div>
      </PanelSection>

      <PanelSection
        section-id="script"
        :title="t('inspector.sectionScript')"
        :collapsed="uiStore.isSectionCollapsed('script')"
        @toggle="uiStore.toggleSection('script')"
      >
        <ScriptSection />
      </PanelSection>

      <PanelSection
        section-id="export"
        :title="t('inspector.sectionExport')"
        :collapsed="uiStore.isSectionCollapsed('export')"
        @toggle="uiStore.toggleSection('export')"
      >
        <ExportSection />
      </PanelSection>
    </div>
  </aside>
</template>
