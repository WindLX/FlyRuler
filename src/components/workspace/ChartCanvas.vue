<script setup lang="ts">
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

function onLayoutUpdated(nextLayout: LayoutItem[]) {
  chartStore.updateLayout(nextLayout)
}
</script>

<template>
  <section class="panel-surface flex min-h-0 flex-col rounded-lg p-3">
    <div class="mb-4 flex items-center justify-between gap-3">
      <div>
        <h2 class="text-sm font-semibold tracking-[0.16em] text-(--text-muted) uppercase">
          {{ t('canvas.title') }}
        </h2>
        <p class="mt-1 text-sm text-(--text-secondary)">
          {{ t('canvas.description') }}
        </p>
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
        :row-height="72"
        :is-draggable="true"
        :is-resizable="true"
        :responsive="false"
        :margin="[14, 14]"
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
