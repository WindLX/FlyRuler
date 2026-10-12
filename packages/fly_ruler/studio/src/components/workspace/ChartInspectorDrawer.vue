<script setup lang="ts">
/** 检查器只拥有当前图表及其曲线的编辑入口。 */
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import { SlidersHorizontal } from 'lucide-vue-next'
import { BaseEmptyState, PanelSection } from '@ui'
import CurveEditor from '../inspector/CurveEditor.vue'
import { useChartStore } from '@/stores/chartStore'
import { useUiStore } from '@/stores/uiStore'
import type { ChartModel } from '@/types'
const emit = defineEmits<{
  locateModelPort: [target: { resourceId: string; identity: string; portPath: string }]
}>()
const charts = useChartStore()
const ui = useUiStore()
const { t } = useI18n()
const chart = computed(() => charts.selectedChart)
const hasRight = computed(() => chart.value?.curveStyles.some((style) => style.axis === 'right'))
const numberFields = computed(() =>
  hasRight.value
    ? (['yMin', 'yMax', 'yRightMin', 'yRightMax'] as const)
    : (['yMin', 'yMax'] as const),
)
function setPanel(patch: Partial<Omit<ChartModel, 'id' | 'curveStyles'>>) {
  if (chart.value) charts.updatePanel(chart.value.id, patch)
}
function text(event: Event) {
  return (event.target as HTMLInputElement).value
}
function number(event: Event) {
  const value = text(event)
  return value === '' ? undefined : Number(value)
}
function zoom(field: 'zoomStartValue' | 'zoomEndValue', event: Event) {
  if (chart.value) charts.updateChartViewState(chart.value.id, { [field]: number(event) })
}
</script>
<template>
  <aside class="inspector-panel">
    <header class="workbench-heading border-b border-(--border-color)">
      <SlidersHorizontal :size="14" class="text-(--accent)" /><strong>{{
        t('inspector.title')
      }}</strong
      ><span v-if="chart" class="inspector-badge">{{ chart.title }}</span>
    </header>
    <BaseEmptyState v-if="!chart" :title="t('inspector.emptyTitle')" description="" />
    <div v-else class="min-h-0 flex-1 overflow-y-auto">
      <PanelSection
        density="comfortable"
        section-id="chart"
        :title="t('inspector.sectionChart')"
        :collapsed="ui.isSectionCollapsed('chart')"
        @toggle="ui.toggleSection('chart')"
      >
        <label class="inspector-field"
          ><span>{{ t('inspector.chartTitle') }}</span
          ><input :value="chart.title" @input="setPanel({ title: text($event) })"
        /></label>
        <div class="inspector-checks">
          <label
            ><input
              type="checkbox"
              :checked="chart.linked !== false"
              @change="setPanel({ linked: ($event.target as HTMLInputElement).checked })"
            />{{ t('plot.linkTime') }}</label
          ><label
            ><input
              type="checkbox"
              :checked="chart.legend !== false"
              @change="setPanel({ legend: ($event.target as HTMLInputElement).checked })"
            />{{ t('plot.legend') }}</label
          >
        </div>
      </PanelSection>
      <PanelSection
        density="comfortable"
        section-id="axes"
        :title="t('workbench.axes')"
        :collapsed="ui.isSectionCollapsed('axes')"
        @toggle="ui.toggleSection('axes')"
      >
        <div class="inspector-grid">
          <label v-for="field in ['xLabel', 'yLabel'] as const" :key="field" class="inspector-field"
            ><span>{{ t(`plot.${field}`) }}</span
            ><input :value="chart[field]" @input="setPanel({ [field]: text($event) })"
          /></label>
          <label v-if="hasRight" class="inspector-field col-span-2"
            ><span>{{ t('plot.yRightLabel') }}</span
            ><input :value="chart.yRightLabel" @input="setPanel({ yRightLabel: text($event) })"
          /></label>
          <label v-for="field in numberFields" :key="field" class="inspector-field"
            ><span>{{ t(`plot.${field}`) }}</span
            ><input
              type="number"
              :value="chart[field]"
              :placeholder="t('workbench.auto')"
              @change="setPanel({ [field]: number($event) })"
          /></label>
          <label
            v-for="field in ['zoomStartValue', 'zoomEndValue'] as const"
            :key="field"
            class="inspector-field"
            ><span>{{ t(`plot.${field}`) }}</span
            ><input
              type="number"
              :value="chart.viewState?.[field]"
              :placeholder="t('workbench.auto')"
              @change="zoom(field, $event)"
          /></label>
        </div>
      </PanelSection>
      <PanelSection
        density="comfortable"
        section-id="curves"
        :title="t('inspector.sectionCurves')"
        :count="chart.curveStyles.length"
        :collapsed="ui.isSectionCollapsed('curves')"
        @toggle="ui.toggleSection('curves')"
      >
        <div class="space-y-2">
          <CurveEditor
            v-for="style in chart.curveStyles"
            :key="style.curveKey"
            :chart-id="chart.id"
            :style="style"
            @locate-model-port="emit('locateModelPort', $event)"
          />
        </div>
      </PanelSection>
    </div>
  </aside>
</template>
