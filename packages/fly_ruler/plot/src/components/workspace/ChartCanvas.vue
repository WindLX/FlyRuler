<script setup lang="ts">
/**
 * 图表画布：以可拖拽/缩放的网格布局展示全部图表卡片，无图表时给出空状态。
 */
import { computed } from 'vue'
import { LineChart } from 'lucide-vue-next'
import { GridItem, GridLayout } from 'vue3-grid-layout-next'
import { useI18n } from 'vue-i18n'

import BaseButton from '../base/BaseButton.vue'
import BaseEmptyState from '../base/BaseEmptyState.vue'
import BaseStatBadge from '../base/BaseStatBadge.vue'
import ChartCard from './ChartCard.vue'

import { useChartStore } from '@/stores/chartStore'
import type { LayoutItem } from '@/types'

const chartStore = useChartStore()
const { t } = useI18n()

const layoutModel = computed(() => chartStore.layout)

/**
 * 网格布局调整完成后写回 store。
 *
 * @param nextLayout 布局组件回传的最新 `LayoutItem[]`。
 */
function onLayoutUpdated(nextLayout: LayoutItem[]) {
  chartStore.updateLayout(nextLayout)
}
</script>

<template>
  <section class="panel-surface flex min-h-0 flex-col">
    <div class="flex h-6.5 items-center justify-between border-b border-(--border-color) px-2">
      <div class="flex items-center gap-2">
        <h2 class="tool-label">
          {{ t('canvas.title') }}
        </h2>
      </div>
      <BaseStatBadge tone="accent">{{
        t('common.chartsCount', { count: chartStore.charts.length })
      }}</BaseStatBadge>
    </div>

    <div class="min-h-0 flex-1 overflow-auto">
      <grid-layout
        v-if="chartStore.charts.length > 0"
        :layout="layoutModel"
        :col-num="12"
        :row-height="64"
        :is-draggable="true"
        :is-resizable="true"
        :responsive="false"
        :margin="[6, 6]"
        @layout-updated="onLayoutUpdated"
      >
        <grid-item
          v-for="item in chartStore.layout"
          :key="item.i"
          :x="item.x"
          :y="item.y"
          :w="item.w"
          :h="item.h"
          :i="item.i"
          :min-w="item.minW"
          :min-h="item.minH"
          class="chart-grid-item"
        >
          <ChartCard :chart-id="item.i" />
        </grid-item>
      </grid-layout>

      <BaseEmptyState
        v-else
        :title="t('canvas.emptyTitle')"
        :description="t('canvas.emptyDescription')"
      >
        <template #icon>
          <LineChart class="h-5 w-5 text-(--text-muted)" />
        </template>
        <template #actions>
          <BaseButton tone="primary" @click="chartStore.addChart()">
            {{ t('common.createChart') }}
          </BaseButton>
        </template>
      </BaseEmptyState>
    </div>
  </section>
</template>
