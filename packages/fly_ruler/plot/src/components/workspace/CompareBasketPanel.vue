<script setup lang="ts">
/**
 * 对比篮面板：列出一待对比曲线，可整体追加到当前图表，或逐条移除、清空。
 */
import { computed } from 'vue'
import { FolderPlus, Rows3, Trash2 } from 'lucide-vue-next'
import { useI18n } from 'vue-i18n'

import BaseButton from '../base/BaseButton.vue'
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
/** 仅在对比篮非空且已选中图表时允许追加。 */
const canAppendToSelectedChart = computed(
  () => items.value.length > 0 && Boolean(chartStore.selectedChartId),
)
/** 对比篮条目 + 其展示信息。 */
const basketRows = computed(() =>
  items.value.map((item) => ({
    item,
    display: formatCurveDisplay(item.curveKey, seriesStore.registry[item.curveKey] ?? null),
  })),
)

/** 把对比篮中的全部曲线追加到当前图表，随后清空对比篮。 */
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

/** 打开清空对比篮的确认框。 */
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
  <section class="basket-dock">
    <div class="basket-header">
      <div class="flex min-w-0 items-center gap-2">
        <h2 class="tool-label">{{ t('basketPanel.title') }}</h2>
        <BaseStatBadge tone="accent">{{
          t('common.curvesCount', { count: items.length })
        }}</BaseStatBadge>
      </div>

      <div class="flex items-center justify-end gap-1">
        <BaseButton
          tone="default"
          size="sm"
          :disabled="!canAppendToSelectedChart"
          @click="addToActiveChart"
        >
          <FolderPlus class="h-3.5 w-3.5" />
          {{ t('basketPanel.addToSelectedChart') }}
        </BaseButton>
        <BaseButton tone="danger" size="sm" :disabled="items.length === 0" @click="requestClear">
          <Trash2 class="h-3.5 w-3.5" />
          {{ t('basketPanel.clear') }}
        </BaseButton>
      </div>
    </div>

    <div class="basket-body" data-testid="basket-body">
      <div v-if="items.length > 0" class="max-h-40 scrollbar-thin overflow-y-auto">
        <div v-for="row in basketRows" :key="row.item.curveKey" class="basket-row">
          <div class="min-w-0" :title="row.display.fullLabel">
            <p class="truncate text-[11px] font-semibold text-(--text-primary)">
              {{ row.display.path.leaf }}
            </p>
            <p
              v-if="row.display.path.context"
              class="mono truncate text-[10px] text-(--text-muted)"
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
              <Trash2 class="h-3.5 w-3.5" />
            </BaseButton>
          </div>
        </div>
      </div>

      <div v-else class="basket-empty" data-testid="basket-empty">
        <Rows3 class="h-3.5 w-3.5" />
        <span>{{ t('basketPanel.emptyTitle') }}</span>
        <span class="text-(--text-disabled)">{{ t('basketPanel.emptyDescription') }}</span>
      </div>
    </div>
  </section>
</template>
