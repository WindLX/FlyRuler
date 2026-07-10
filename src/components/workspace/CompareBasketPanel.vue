<script setup lang="ts">
import { computed } from 'vue'
import { FolderPlus, Rows3, Trash2 } from 'lucide-vue-next'
import { useI18n } from 'vue-i18n'

import BaseButton from '../base/BaseButton.vue'
import BaseEmptyState from '../base/BaseEmptyState.vue'
import BaseStatBadge from '../base/BaseStatBadge.vue'

import { useChartStore } from '@/stores/chartStore'
import { useSeriesStore } from '@/stores/seriesStore'
import { useUiStore } from '@/stores/uiStore'
import { formatCurveDisplay } from '@/utils/display'

const chartStore = useChartStore()
const seriesStore = useSeriesStore()
const uiStore = useUiStore()
const { t } = useI18n()

const items = computed(() => seriesStore.basket)
const canAppendToSelectedChart = computed(
  () => items.value.length > 0 && Boolean(chartStore.selectedChartId),
)
const basketRows = computed(() =>
  items.value.map((item) => ({
    item,
    display: formatCurveDisplay(item.curveKey, seriesStore.registry[item.curveKey] ?? null),
  })),
)

function addToActiveChart() {
  if (!chartStore.selectedChartId) {
    return
  }
  chartStore.addCurvesToChart(chartStore.selectedChartId, seriesStore.basketCurveKeys)
  uiStore.pushToast({
    title: t('basketPanel.appendChartTitle'),
    description: t('basketPanel.appendChartDescription', {
      count: seriesStore.basketCurveKeys.length,
      chartTitle: chartStore.selectedChart?.title ?? t('chart.defaultTitle'),
    }),
    tone: 'success',
  })
  seriesStore.clearBasket()
}

function requestClear() {
  uiStore.openDialog({
    title: t('basketPanel.clearTitle'),
    description: t('basketPanel.clearDescription'),
    tone: 'danger',
    payload: { kind: 'clear-basket' },
  })
}
</script>

<template>
  <section class="dock-surface overflow-hidden rounded-lg">
    <div class="flex min-h-11 items-center justify-between gap-3 px-4 py-2">
      <div class="flex min-w-0 items-center gap-3">
        <div>
          <h2 class="tool-label">{{ t('basketPanel.title') }}</h2>
          <p class="text-xs text-(--text-secondary)">
            {{ t('common.stagedCurvesCount', { count: items.length }) }}
          </p>
        </div>
        <BaseStatBadge tone="accent">{{
          t('common.curvesCount', { count: items.length })
        }}</BaseStatBadge>
      </div>

      <div class="flex flex-wrap items-center justify-end gap-2">
        <BaseButton
          tone="default"
          size="sm"
          :disabled="!canAppendToSelectedChart"
          @click="addToActiveChart"
        >
          <FolderPlus class="h-4 w-4" />
          {{ t('basketPanel.addToSelectedChart') }}
        </BaseButton>
        <BaseButton tone="danger" size="sm" :disabled="items.length === 0" @click="requestClear">
          <Trash2 class="h-4 w-4" />
          {{ t('basketPanel.clear') }}
        </BaseButton>
      </div>
    </div>

    <div class="border-t border-(--border-color) bg-(--card-bg)">
      <div v-if="items.length > 0" class="max-h-55 scrollbar-thin overflow-y-auto">
        <div
          class="grid grid-cols-[minmax(0,1.5fr)_minmax(0,1fr)_auto] gap-3 border-b border-(--border-color) px-4 py-2 text-[11px] font-semibold tracking-[0.12em] text-(--text-muted) uppercase"
        >
          <span>{{ t('common.curve') }}</span>
          <span>{{ t('common.sourceKey') }}</span>
          <span>{{ t('common.action') }}</span>
        </div>
        <div
          v-for="row in basketRows"
          :key="row.item.curveKey"
          class="grid grid-cols-[minmax(0,1.5fr)_minmax(0,1fr)_auto] gap-3 border-b border-(--border-color) px-4 py-2.5 last:border-b-0"
        >
          <div class="min-w-0" :title="row.display.fullLabel">
            <p class="text-clamp-2 break-anywhere text-sm font-semibold text-(--text-primary)">
              {{ row.display.path.leaf }}
            </p>
            <p
              v-if="row.display.path.context"
              class="mono text-clamp-2 break-anywhere mt-1 text-xs text-(--text-muted)"
            >
              {{ row.display.path.context }}
            </p>
          </div>
          <div class="flex min-w-0 flex-wrap items-start gap-1.5">
            <span class="identity-chip max-w-full">
              <span>{{ row.display.sourceLabel }}</span>
            </span>
            <span class="identity-chip shrink-0">
              <span>{{ row.display.batchLabel }}</span>
            </span>
          </div>
          <div class="flex justify-end">
            <BaseButton
              size="sm"
              tone="ghost"
              icon-only
              :aria-label="t('common.remove')"
              :title="t('common.remove')"
              @click="seriesStore.removeFromBasket(row.item.curveKey)"
            >
              <Trash2 class="h-4 w-4" />
            </BaseButton>
          </div>
        </div>
      </div>

      <BaseEmptyState
        v-else
        class="m-3"
        :title="t('basketPanel.emptyTitle')"
        :description="t('basketPanel.emptyDescription')"
      >
        <template #icon>
          <Rows3 class="h-5 w-5 text-(--text-muted)" />
        </template>
      </BaseEmptyState>
    </div>
  </section>
</template>
