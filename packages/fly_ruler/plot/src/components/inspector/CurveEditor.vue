<script setup lang="ts">
/**
 * 单条曲线的编辑卡：展示来源/批次/变量路径，可展开调整别名、颜色、线型、线宽、
 * 数值轴与所属图表，并查看与 Graph 检视面板一致的模型端口详情。
 */
import { computed, ref } from 'vue'
import { ChevronDown, Eye, EyeOff, Trash2 } from 'lucide-vue-next'
import { useI18n } from 'vue-i18n'

import { BaseButton, BaseSelect } from '@ui'
import CurvePortCard from './CurvePortCard.vue'

import { useArtifactStore } from '@/stores/artifactStore'
import { useChartStore } from '@/stores/chartStore'
import { useSeriesStore } from '@/stores/seriesStore'
import { useUiStore } from '@/stores/uiStore'
import { formatCurveDisplay } from '@/utils/display'
import { selectionFromCurveKey } from '@/utils/workspace'
import { requestRemoveCurve } from '@/utils/dialog'
import type { AxisSide, ChartCurveStyle } from '@/types'

const props = defineProps<{
  /** 所属图表 id。 */
  chartId: string
  /** 曲线样式。 */
  style: ChartCurveStyle
}>()

const chartStore = useChartStore()
const seriesStore = useSeriesStore()
const artifacts = useArtifactStore()
const uiStore = useUiStore()
const { t } = useI18n()

const expanded = ref(false)

const display = computed(() =>
  formatCurveDisplay(props.style.curveKey, seriesStore.registry[props.style.curveKey] ?? null),
)
const selection = computed(() => selectionFromCurveKey(props.style.curveKey))
const confidence = computed(() =>
  selection.value
    ? artifacts.confidenceFor(selection.value.sourceId, selection.value.column)
    : 'unlinked',
)
const axisValue = computed(() => props.style.axis ?? 'auto')

/**
 * 更新当前曲线的样式字段。
 *
 * @param patch 需要合并写入的样式片段。
 */
function patchStyle(patch: Partial<ChartCurveStyle>): void {
  chartStore.updateCurveStyle(props.chartId, props.style.curveKey, patch)
}

/** 数值轴选择：`auto` 表示跟随图表默认轴。 */
function onAxisChange(value: string): void {
  if (value === 'auto') {
    patchStyle({ axis: undefined })
    return
  }
  if (value === 'left' || value === 'right') {
    patchStyle({ axis: value as AxisSide })
  }
}

/** 把曲线移动到另一张图表。 */
function onMoveChange(event: Event): void {
  const target = (event.target as HTMLSelectElement).value
  if (target && target !== props.chartId) {
    chartStore.moveCurve(props.chartId, target, props.style.curveKey)
  }
}

/** 请求从当前图表移除该曲线（由外壳确认后执行）。 */
function requestRemove(): void {
  requestRemoveCurve(uiStore, props.chartId, props.style.curveKey, display.value.fullLabel)
}
</script>

<template>
  <div class="rounded border border-(--border-color) bg-(--card-bg)">
    <div class="flex items-start justify-between gap-2 p-2">
      <button
        type="button"
        class="min-w-0 flex-1 text-left"
        :title="display.fullLabel"
        @click="expanded = !expanded"
      >
        <div class="mb-1 flex min-w-0 flex-wrap items-center gap-1">
          <span class="rounded bg-(--accent-soft) px-1 py-px text-[10px] text-(--accent)">
            {{ display.sourceLabel }}
          </span>
          <span class="rounded bg-(--panel-muted) px-1 py-px text-[10px] text-(--text-secondary)">
            {{ display.batchLabel }}
          </span>
          <span
            class="rounded px-1 py-px text-[10px] font-semibold"
            :class="{
              'bg-(--accent-soft) text-(--accent)': confidence === 'exact',
              'bg-(--warning)/10 text-(--warning)': confidence === 'inferred',
              'bg-(--card-bg-soft) text-(--text-disabled)': confidence === 'unlinked',
            }"
          >
            {{ t(`sourceLibrary.confidence.${confidence}`) }}
          </span>
        </div>
        <p class="truncate text-[11px] font-semibold text-(--text-primary)">
          <span :style="{ color: style.color }">●</span>
          {{ style.alias || display.path.leaf }}
        </p>
        <p v-if="display.path.context" class="mono truncate text-[10px] text-(--text-muted)">
          {{ display.path.context }}
        </p>
      </button>
      <div class="flex shrink-0 items-center gap-0.5">
        <BaseButton
          size="xs"
          icon-only
          tone="ghost"
          :aria-label="style.visible ? t('common.hide') : t('common.show')"
          :title="style.visible ? t('common.hide') : t('common.show')"
          @click="patchStyle({ visible: !style.visible })"
        >
          <Eye v-if="style.visible" :size="12" />
          <EyeOff v-else :size="12" />
        </BaseButton>
        <BaseButton
          size="xs"
          icon-only
          tone="danger"
          :aria-label="t('inspector.removeCurve')"
          :title="t('inspector.removeCurve')"
          @click="requestRemove"
        >
          <Trash2 :size="12" />
        </BaseButton>
        <BaseButton
          size="xs"
          icon-only
          tone="ghost"
          :aria-label="t('common.expand')"
          @click="expanded = !expanded"
        >
          <ChevronDown :size="12" :class="{ '-rotate-90': !expanded }" />
        </BaseButton>
      </div>
    </div>

    <div v-if="expanded" class="space-y-2 border-t border-(--border-color) p-2">
      <label class="block">
        <span class="tool-label">{{ t('inspector.alias') }}</span>
        <input
          :value="style.alias"
          class="mt-0.5 h-6 w-full rounded border border-(--border-color) bg-(--card-bg) px-1.5 text-[11px] text-(--text-primary) outline-none focus:border-(--accent)"
          :placeholder="t('inspector.aliasPlaceholder')"
          @input="patchStyle({ alias: ($event.target as HTMLInputElement).value })"
        />
      </label>

      <div class="grid grid-cols-2 gap-2">
        <label class="flex flex-col gap-0.5">
          <span class="tool-label">{{ t('common.color') }}</span>
          <input
            :value="style.color"
            type="color"
            class="h-6 rounded border border-(--border-color) bg-(--card-bg) px-1"
            @input="patchStyle({ color: ($event.target as HTMLInputElement).value })"
          />
        </label>
        <BaseSelect
          :model-value="style.linePattern"
          :label="t('common.line')"
          @update:model-value="
            (value) => patchStyle({ linePattern: value as ChartCurveStyle['linePattern'] })
          "
        >
          <option value="solid">{{ t('inspector.linePattern.solid') }}</option>
          <option value="dashed">{{ t('inspector.linePattern.dashed') }}</option>
          <option value="dotted">{{ t('inspector.linePattern.dotted') }}</option>
        </BaseSelect>
      </div>

      <label class="block">
        <span class="tool-label">{{ t('inspector.lineWidth') }}</span>
        <input
          :value="style.lineWidth"
          type="range"
          min="1"
          max="4"
          step="0.5"
          class="w-full"
          @input="patchStyle({ lineWidth: Number(($event.target as HTMLInputElement).value) })"
        />
      </label>

      <div class="grid grid-cols-2 gap-2">
        <BaseSelect
          :model-value="axisValue"
          :label="t('inspector.axis')"
          @update:model-value="onAxisChange"
        >
          <option value="auto">{{ t('inspector.axisAuto') }}</option>
          <option value="left">{{ t('chart.axisLeft') }}</option>
          <option value="right">{{ t('chart.axisRight') }}</option>
        </BaseSelect>
        <label class="flex flex-col gap-0.5">
          <span class="tool-label">{{ t('inspector.moveTo') }}</span>
          <select
            class="h-6 rounded border border-(--border-color) bg-(--card-bg) px-1 text-[11px] text-(--text-primary) outline-none focus:border-(--accent)"
            :value="chartId"
            @change="onMoveChange"
          >
            <option v-for="panel in chartStore.charts" :key="panel.id" :value="panel.id">
              {{ panel.title }}
            </option>
          </select>
        </label>
      </div>

      <CurvePortCard v-if="selection" :source-id="selection.sourceId" :column="selection.column" />
    </div>
  </div>
</template>
