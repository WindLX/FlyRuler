<script setup lang="ts">
/** 单条曲线的元信息和样式表单；每个字段采用统一的上方标签。 */
import { computed, ref } from 'vue'
import { ChevronDown, Eye, EyeOff, Trash2 } from 'lucide-vue-next'
import { useI18n } from 'vue-i18n'
import { BaseButton } from '@ui'
import CurvePortCard from './CurvePortCard.vue'
import { useChartStore } from '@/stores/chartStore'
import { useSeriesStore } from '@/stores/seriesStore'
import { useUiStore } from '@/stores/uiStore'
import { formatCurveDisplay } from '@/utils/display'
import { selectionFromCurveKey } from '@/utils/workspace'
import { requestRemoveCurve } from '@/utils/dialog'
import { currentDocumentStoreId } from '@/composables/documentContext'
import type { ChartCurveStyle } from '@/types'
const props = defineProps<{ chartId: string; style: ChartCurveStyle }>()
const emit = defineEmits<{
  locateModelPort: [target: { resourceId: string; identity: string; portPath: string }]
}>()
const charts = useChartStore()
const series = useSeriesStore()
const ui = useUiStore()
const documentStoreId = currentDocumentStoreId()
const { t } = useI18n()
const expanded = ref(false)
const display = computed(() =>
  formatCurveDisplay(props.style.curveKey, series.registry[props.style.curveKey] ?? null),
)
const selection = computed(() => selectionFromCurveKey(props.style.curveKey))
function patch(value: Partial<ChartCurveStyle>) {
  charts.updateCurveStyle(props.chartId, props.style.curveKey, value)
}
function value(event: Event) {
  return (event.target as HTMLInputElement | HTMLSelectElement).value
}
function line(event: Event) {
  const next = value(event)
  if (next === 'solid' || next === 'dashed' || next === 'dotted') patch({ linePattern: next })
}
function axis(event: Event) {
  const next = value(event)
  if (next === 'left' || next === 'right') patch({ axis: next })
  else patch({ axis: undefined })
}
function width(event: Event) {
  const next = Number(value(event))
  if (Number.isFinite(next) && next > 0) patch({ lineWidth: next })
}
function move(event: Event) {
  const id = value(event)
  if (id && id !== props.chartId) charts.moveCurve(props.chartId, id, props.style.curveKey)
}
function remove() {
  requestRemoveCurve(
    ui,
    props.chartId,
    props.style.curveKey,
    display.value.fullLabel,
    documentStoreId,
  )
}
</script>
<template>
  <section class="curve-style-card">
    <header class="curve-row-heading">
      <button
        class="curve-summary"
        :title="display.fullLabel"
        :aria-expanded="expanded"
        @click="expanded = !expanded"
      >
        <span class="curve-row-title"
          ><span class="curve-color" :style="{ background: style.color }" /><span>{{
            style.alias || display.path.leaf
          }}</span></span
        >
        <span class="curve-row-source">{{ display.sourceLabel }} · {{ display.batchLabel }}</span>
      </button>
      <div class="curve-actions">
        <BaseButton
          size="xs"
          icon-only
          tone="ghost"
          :aria-label="style.visible ? t('common.hide') : t('common.show')"
          :title="style.visible ? t('common.hide') : t('common.show')"
          @click="patch({ visible: !style.visible })"
          ><Eye v-if="style.visible" :size="13" /><EyeOff v-else :size="13"
        /></BaseButton>
        <BaseButton
          size="xs"
          icon-only
          tone="ghost"
          class="text-(--danger)"
          :aria-label="t('inspector.removeCurve')"
          :title="t('inspector.removeCurve')"
          @click="remove"
          ><Trash2 :size="13"
        /></BaseButton>
        <BaseButton
          size="xs"
          icon-only
          tone="ghost"
          :aria-label="expanded ? t('common.collapse') : t('common.expand')"
          :title="expanded ? t('common.collapse') : t('common.expand')"
          @click="expanded = !expanded"
          ><ChevronDown :size="13" :class="{ '-rotate-90': !expanded }"
        /></BaseButton>
      </div>
    </header>
    <div v-if="expanded" class="curve-row-form">
      <CurvePortCard
        v-if="selection"
        :source-id="selection.sourceId"
        :column="selection.column"
        @locate="emit('locateModelPort', $event)"
      />
      <label class="curve-field"
        ><span>{{ t('inspector.alias') }}</span
        ><input :value="style.alias" @input="patch({ alias: value($event) })"
      /></label>
      <div class="curve-fields-row">
        <label class="curve-field"
          ><span>{{ t('common.color') }}</span
          ><span class="curve-color-field"
            ><input
              type="color"
              :value="style.color"
              :aria-label="t('common.color')"
              @input="patch({ color: value($event) })"
            /><code>{{ style.color }}</code></span
          ></label
        >
        <label class="curve-field"
          ><span>{{ t('common.line') }}</span
          ><select :value="style.linePattern" @change="line">
            <option value="solid">{{ t('inspector.linePattern.solid') }}</option>
            <option value="dashed">{{ t('inspector.linePattern.dashed') }}</option>
            <option value="dotted">{{ t('inspector.linePattern.dotted') }}</option>
          </select></label
        >
      </div>
      <div class="curve-fields-row">
        <label class="curve-field"
          ><span>{{ t('inspector.lineWidth') }}</span
          ><input type="number" min="0.5" step="0.5" :value="style.lineWidth" @change="width"
        /></label>
        <label class="curve-field"
          ><span>{{ t('inspector.axis') }}</span
          ><select :value="style.axis ?? 'auto'" @change="axis">
            <option value="auto">{{ t('inspector.axisAuto') }}</option>
            <option value="left">{{ t('chart.axisLeft') }}</option>
            <option value="right">{{ t('chart.axisRight') }}</option>
          </select></label
        >
      </div>
      <label class="curve-field"
        ><span>{{ t('inspector.moveTo') }}</span
        ><select :value="chartId" @change="move">
          <option v-for="chart in charts.charts" :key="chart.id" :value="chart.id">
            {{ chart.title }}
          </option>
        </select></label
      >
    </div>
  </section>
</template>
