<script setup lang="ts">
import { Eye, EyeOff, SlidersHorizontal, Trash2 } from 'lucide-vue-next'
import { useI18n } from 'vue-i18n'

import BaseButton from '../base/BaseButton.vue'
import BaseEmptyState from '../base/BaseEmptyState.vue'
import BaseSelect from '../base/BaseSelect.vue'

import { useChartStore } from '@/stores/chartStore'
import { useSeriesStore } from '@/stores/seriesStore'
import { useUiStore } from '@/stores/uiStore'

const chartStore = useChartStore()
const seriesStore = useSeriesStore()
const uiStore = useUiStore()
const { t } = useI18n()

function onTitleInput(event: Event) {
  const target = event.target as HTMLInputElement
  if (chartStore.selectedChart) {
    chartStore.updateChartTitle(chartStore.selectedChart.id, target.value)
  }
}

function onAliasInput(curveKey: string, event: Event) {
  const target = event.target as HTMLInputElement
  if (chartStore.selectedChart) {
    chartStore.updateCurveStyle(chartStore.selectedChart.id, curveKey, {
      alias: target.value,
    })
  }
}

function onColorInput(curveKey: string, event: Event) {
  const target = event.target as HTMLInputElement
  if (chartStore.selectedChart) {
    chartStore.updateCurveStyle(chartStore.selectedChart.id, curveKey, {
      color: target.value,
    })
  }
}

function onLineWidthInput(curveKey: string, event: Event) {
  const target = event.target as HTMLInputElement
  if (chartStore.selectedChart) {
    chartStore.updateCurveStyle(chartStore.selectedChart.id, curveKey, {
      lineWidth: Number(target.value),
    })
  }
}

function setLinePattern(curveKey: string, value: string) {
  if (chartStore.selectedChart && (value === 'solid' || value === 'dashed' || value === 'dotted')) {
    chartStore.updateCurveStyle(chartStore.selectedChart.id, curveKey, {
      linePattern: value,
    })
  }
}

function toggleVisible(curveKey: string, visible: boolean) {
  if (chartStore.selectedChart) {
    chartStore.updateCurveStyle(chartStore.selectedChart.id, curveKey, {
      visible: !visible,
    })
  }
}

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
  <aside class="panel-surface scrollbar-thin flex min-h-0 flex-col rounded-lg p-3">
    <div class="mb-4">
      <h2 class="text-sm font-semibold tracking-[0.16em] text-(--text-muted) uppercase">
        {{ t('inspector.title') }}
      </h2>
      <p class="mt-1 text-sm text-(--text-secondary)">
        {{ t('inspector.description') }}
      </p>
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

    <div v-else class="scrollbar-thin min-h-0 space-y-4 overflow-y-auto pr-1">
      <div class="rounded-md border border-(--border-color) bg-(--card-bg) p-3">
        <label class="flex flex-col gap-2">
          <span class="tool-label">{{ t('inspector.chartTitle') }}</span>
          <input
            :value="chartStore.selectedChart.title"
            class="min-h-9 rounded-md border border-(--border-color) bg-(--card-bg) px-3 text-sm text-(--text-primary) focus-visible:ring-2 focus-visible:ring-(--accent) focus-visible:outline-none"
            @input="onTitleInput"
          />
        </label>
      </div>

      <div
        v-for="curveStyle in chartStore.selectedChart.curveStyles"
        :key="curveStyle.curveKey"
        class="rounded-md border border-(--border-color) bg-(--card-bg) p-3"
      >
        <div class="flex items-start justify-between gap-3">
          <div>
            <p class="text-sm font-semibold text-(--text-primary)">
              {{ seriesStore.registry[curveStyle.curveKey]?.defaultLabel ?? curveStyle.curveKey }}
            </p>
            <p class="mono mt-1 text-xs text-(--text-muted)">{{ curveStyle.curveKey }}</p>
          </div>
          <BaseButton
            size="sm"
            tone="ghost"
            icon-only
            :aria-label="curveStyle.visible ? t('common.hide') : t('common.show')"
            :title="curveStyle.visible ? t('common.hide') : t('common.show')"
            @click="toggleVisible(curveStyle.curveKey, curveStyle.visible)"
          >
            <EyeOff v-if="curveStyle.visible" class="h-4 w-4" />
            <Eye v-else class="h-4 w-4" />
          </BaseButton>
        </div>

        <div class="mt-4 grid gap-3">
          <label class="flex flex-col gap-2">
            <span class="tool-label">{{ t('inspector.alias') }}</span>
            <input
              :value="curveStyle.alias"
              class="min-h-9 rounded-md border border-(--border-color) bg-(--card-bg) px-3 text-sm text-(--text-primary) focus-visible:ring-2 focus-visible:ring-(--accent) focus-visible:outline-none"
              :placeholder="t('inspector.aliasPlaceholder')"
              @input="onAliasInput(curveStyle.curveKey, $event)"
            />
          </label>

          <div class="grid grid-cols-2 gap-3">
            <label class="flex flex-col gap-2">
              <span class="tool-label">{{ t('common.color') }}</span>
              <input
                :value="curveStyle.color"
                type="color"
                class="h-9 rounded-md border border-(--border-color) bg-(--card-bg) px-2"
                @input="onColorInput(curveStyle.curveKey, $event)"
              />
            </label>
            <BaseSelect
              :model-value="curveStyle.linePattern"
              :label="t('common.line')"
              @update:model-value="(value) => setLinePattern(curveStyle.curveKey, value)"
            >
              <option value="solid">{{ t('inspector.linePattern.solid') }}</option>
              <option value="dashed">{{ t('inspector.linePattern.dashed') }}</option>
              <option value="dotted">{{ t('inspector.linePattern.dotted') }}</option>
            </BaseSelect>
          </div>

          <label class="flex flex-col gap-2">
            <span class="tool-label">{{ t('inspector.lineWidth') }}</span>
            <input
              :value="curveStyle.lineWidth"
              type="range"
              min="1"
              max="4"
              step="0.5"
              @input="onLineWidthInput(curveStyle.curveKey, $event)"
            />
          </label>

          <BaseButton size="sm" tone="danger" @click="requestRemoveCurve(curveStyle.curveKey)">
            <Trash2 class="h-4 w-4" />
            {{ t('inspector.removeCurve') }}
          </BaseButton>
        </div>
      </div>
    </div>
  </aside>
</template>
