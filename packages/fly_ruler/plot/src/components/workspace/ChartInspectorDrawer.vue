<script setup lang="ts">
/**
 * 图表检查器抽屉：编辑当前图表的标题与各曲线的别名、颜色、线型、线宽与可见性。
 */
import { computed } from 'vue'
import { Eye, EyeOff, SlidersHorizontal, Trash2 } from 'lucide-vue-next'
import { useI18n } from 'vue-i18n'

import BaseButton from '../base/BaseButton.vue'
import BaseEmptyState from '../base/BaseEmptyState.vue'
import BaseSelect from '../base/BaseSelect.vue'

import { useChartStore } from '@/stores/chartStore'
import { useSeriesStore } from '@/stores/seriesStore'
import { useUiStore } from '@/stores/uiStore'
import { formatCurveDisplay } from '@/utils/display'

const chartStore = useChartStore()
const seriesStore = useSeriesStore()
const uiStore = useUiStore()
const { t } = useI18n()

/** 当前图表曲线 + 其展示信息（别名、批次、路径）。 */
const curveCards = computed(
  () =>
    chartStore.selectedChart?.curveStyles.map((curveStyle) => ({
      style: curveStyle,
      display: formatCurveDisplay(
        curveStyle.curveKey,
        seriesStore.registry[curveStyle.curveKey] ?? null,
      ),
    })) ?? [],
)

/** 图表标题输入。 */
function onTitleInput(event: Event) {
  const target = event.target as HTMLInputElement
  if (chartStore.selectedChart) {
    chartStore.updateChartTitle(chartStore.selectedChart.id, target.value)
  }
}

/** 曲线别名输入。 */
function onAliasInput(curveKey: string, event: Event) {
  const target = event.target as HTMLInputElement
  if (chartStore.selectedChart) {
    chartStore.updateCurveStyle(chartStore.selectedChart.id, curveKey, {
      alias: target.value,
    })
  }
}

/** 曲线颜色输入。 */
function onColorInput(curveKey: string, event: Event) {
  const target = event.target as HTMLInputElement
  if (chartStore.selectedChart) {
    chartStore.updateCurveStyle(chartStore.selectedChart.id, curveKey, {
      color: target.value,
    })
  }
}

/** 曲线线宽输入（1~4，步长 0.5）。 */
function onLineWidthInput(curveKey: string, event: Event) {
  const target = event.target as HTMLInputElement
  if (chartStore.selectedChart) {
    chartStore.updateCurveStyle(chartStore.selectedChart.id, curveKey, {
      lineWidth: Number(target.value),
    })
  }
}

/** 设置线型，仅接受 `solid`/`dashed`/`dotted`。 */
function setLinePattern(curveKey: string, value: string) {
  if (chartStore.selectedChart && (value === 'solid' || value === 'dashed' || value === 'dotted')) {
    chartStore.updateCurveStyle(chartStore.selectedChart.id, curveKey, {
      linePattern: value,
    })
  }
}

/** 反转曲线的可见状态。 */
function toggleVisible(curveKey: string, visible: boolean) {
  if (chartStore.selectedChart) {
    chartStore.updateCurveStyle(chartStore.selectedChart.id, curveKey, {
      visible: !visible,
    })
  }
}

/** 从当前图表移除曲线并提示。 */
function requestRemoveCurve(curveKey: string) {
  if (!chartStore.selectedChart) {
    return
  }

  chartStore.removeCurveFromChart(chartStore.selectedChart.id, curveKey)
  uiStore.pushToast({
    title: t('shell.curveRemoved'),
    tone: 'info',
  })
}
</script>

<template>
  <aside class="panel-surface flex min-h-0 scrollbar-thin flex-col">
    <div class="flex h-6.5 items-center border-b border-(--border-color) px-2">
      <h2 class="tool-label">
        {{ t('inspector.title') }}
      </h2>
    </div>

    <BaseEmptyState
      v-if="!chartStore.selectedChart"
      :title="t('inspector.emptyTitle')"
      :description="t('inspector.emptyDescription')"
    >
      <template #icon>
        <SlidersHorizontal class="h-5 w-5 text-(--text-muted)" />
      </template>
    </BaseEmptyState>

    <div v-else class="min-h-0 scrollbar-thin space-y-1 overflow-y-auto p-1.5">
      <div class="rounded-[3px] border border-(--border-color) bg-(--card-bg) p-2">
        <label class="flex flex-col gap-1">
          <span class="tool-label">{{ t('inspector.chartTitle') }}</span>
          <input
            :value="chartStore.selectedChart.title"
            class="h-6 rounded-[3px] border border-(--border-color) bg-(--card-bg) px-1.5 text-[11px] text-(--text-primary) focus-visible:ring-1 focus-visible:ring-(--accent) focus-visible:outline-none"
            @input="onTitleInput"
          />
        </label>
      </div>

      <div
        v-for="curveCard in curveCards"
        :key="curveCard.style.curveKey"
        class="rounded-[3px] border border-(--border-color) bg-(--card-bg) p-2"
      >
        <div class="flex items-start justify-between gap-3">
          <div class="min-w-0 flex-1" :title="curveCard.display.fullLabel">
            <div class="mb-2 flex min-w-0 flex-wrap items-center gap-1.5">
              <span class="identity-chip max-w-full">
                <span>{{ curveCard.display.sourceLabel }}</span>
              </span>
              <span class="identity-chip shrink-0">
                <span>{{ curveCard.display.batchLabel }}</span>
              </span>
            </div>
            <p class="text-clamp-2 break-anywhere text-[11px] font-semibold text-(--text-primary)">
              {{ curveCard.display.path.leaf }}
            </p>
            <p
              v-if="curveCard.display.path.context"
              class="mono text-clamp-2 break-anywhere mt-1 text-xs text-(--text-muted)"
            >
              {{ curveCard.display.path.context }}
            </p>
          </div>
          <BaseButton
            size="sm"
            tone="ghost"
            icon-only
            :aria-label="curveCard.style.visible ? t('common.hide') : t('common.show')"
            :title="curveCard.style.visible ? t('common.hide') : t('common.show')"
            @click="toggleVisible(curveCard.style.curveKey, curveCard.style.visible)"
          >
            <EyeOff v-if="curveCard.style.visible" class="h-4 w-4" />
            <Eye v-else class="h-4 w-4" />
          </BaseButton>
        </div>

        <div class="mt-2 grid gap-2">
          <label class="flex flex-col gap-1">
            <span class="tool-label">{{ t('inspector.alias') }}</span>
            <input
              :value="curveCard.style.alias"
              class="h-6 rounded-[3px] border border-(--border-color) bg-(--card-bg) px-1.5 text-[11px] text-(--text-primary) focus-visible:ring-1 focus-visible:ring-(--accent) focus-visible:outline-none"
              :placeholder="t('inspector.aliasPlaceholder')"
              @input="onAliasInput(curveCard.style.curveKey, $event)"
            />
          </label>

          <div class="grid grid-cols-2 gap-2">
            <label class="flex flex-col gap-1">
              <span class="tool-label">{{ t('common.color') }}</span>
              <input
                :value="curveCard.style.color"
                type="color"
                class="h-6 rounded-[3px] border border-(--border-color) bg-(--card-bg) px-1"
                @input="onColorInput(curveCard.style.curveKey, $event)"
              />
            </label>
            <BaseSelect
              :model-value="curveCard.style.linePattern"
              :label="t('common.line')"
              @update:model-value="(value) => setLinePattern(curveCard.style.curveKey, value)"
            >
              <option value="solid">{{ t('inspector.linePattern.solid') }}</option>
              <option value="dashed">{{ t('inspector.linePattern.dashed') }}</option>
              <option value="dotted">{{ t('inspector.linePattern.dotted') }}</option>
            </BaseSelect>
          </div>

          <label class="flex flex-col gap-1">
            <span class="tool-label">{{ t('inspector.lineWidth') }}</span>
            <input
              :value="curveCard.style.lineWidth"
              type="range"
              min="1"
              max="4"
              step="0.5"
              @input="onLineWidthInput(curveCard.style.curveKey, $event)"
            />
          </label>

          <BaseButton size="sm" tone="danger" @click="requestRemoveCurve(curveCard.style.curveKey)">
            <Trash2 class="h-4 w-4" />
            {{ t('inspector.removeCurve') }}
          </BaseButton>
        </div>
      </div>
    </div>
  </aside>
</template>
