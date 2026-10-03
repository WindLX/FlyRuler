<script setup lang="ts">
/**
 * 图表画布：以可拖拽/缩放的网格布局展示全部图表卡片。
 *
 * 无图表时给出三步引导（新建图表 → 选中 → 从左侧加入变量）；
 * 某张图进入全屏时以覆盖层铺满工作区，按 Esc 退出。
 */
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { LineChart, Maximize2, X } from 'lucide-vue-next'
import { GridItem, GridLayout } from 'vue3-grid-layout-next'
import { useI18n } from 'vue-i18n'

import { BaseButton, BaseEmptyState } from '@ui'
import ChartCard from './ChartCard.vue'

import { useChartStore } from '@/stores/chartStore'
import type { LayoutItem } from '@/types'

const chartStore = useChartStore()
const { t } = useI18n()

const fullscreenId = ref<string | null>(null)

const layoutModel = computed(() => chartStore.layout)
const fullscreenChart = computed(() =>
  fullscreenId.value
    ? (chartStore.charts.find((item) => item.id === fullscreenId.value) ?? null)
    : null,
)

const guideSteps = computed(() => [
  t('canvas.guideCreate'),
  t('canvas.guideSelect'),
  t('canvas.guideAdd'),
])

/**
 * 网格布局调整完成后写回 store。
 *
 * @param nextLayout 布局组件回传的最新 `LayoutItem[]`。
 */
function onLayoutUpdated(nextLayout: LayoutItem[]) {
  chartStore.updateLayout(nextLayout)
}

/**
 * 切换某张图的全屏状态。
 *
 * @param chartId 目标图表 id；再次传入同一 id 时退出全屏。
 */
function toggleFullscreen(chartId: string): void {
  fullscreenId.value = fullscreenId.value === chartId ? null : chartId
}

/**
 * 键盘处理：全屏时按 Esc 退出。
 *
 * @param event 键盘事件。
 */
function onKeydown(event: KeyboardEvent): void {
  if (event.key === 'Escape' && fullscreenId.value) {
    fullscreenId.value = null
  }
}

onMounted(() => {
  window.addEventListener('keydown', onKeydown)
})

onBeforeUnmount(() => {
  window.removeEventListener('keydown', onKeydown)
})
</script>

<template>
  <section
    class="flex min-h-0 flex-col overflow-hidden rounded-md border border-(--border-color) bg-(--panel-bg)"
  >
    <div
      class="flex h-7 shrink-0 items-center justify-between border-b border-(--border-color) bg-(--panel-muted) px-2"
    >
      <h2 class="tool-label">
        {{ t('canvas.title') }}
      </h2>
      <span
        class="rounded bg-(--accent-soft) px-1.5 py-px text-[10px] font-semibold text-(--accent)"
      >
        {{ t('common.chartsCount', { count: chartStore.charts.length }) }}
      </span>
    </div>

    <div class="min-h-0 flex-1 overflow-auto p-1.5">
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
          <ChartCard :chart-id="item.i" @fullscreen="toggleFullscreen" />
        </grid-item>
      </grid-layout>

      <BaseEmptyState
        v-else
        :title="t('canvas.emptyTitle')"
        :description="t('canvas.emptyDescription')"
      >
        <template #icon>
          <LineChart class="text-(--text-muted)" :size="20" />
        </template>
        <template #actions>
          <ol class="mb-1 space-y-0.5 text-left text-[11px] text-(--text-secondary)">
            <li v-for="(step, index) in guideSteps" :key="step">{{ index + 1 }}. {{ step }}</li>
          </ol>
          <BaseButton tone="primary" @click="chartStore.addChart()">
            {{ t('common.createChart') }}
          </BaseButton>
        </template>
      </BaseEmptyState>
    </div>
  </section>

  <Teleport to="body">
    <div
      v-if="fullscreenChart"
      class="fixed inset-0 z-80 flex flex-col gap-1 bg-(--shell-bg) p-2"
      role="dialog"
      :aria-label="t('canvas.fullscreen')"
    >
      <div class="flex shrink-0 items-center justify-between px-1">
        <span class="flex items-center gap-1.5 text-[11px] font-semibold text-(--text-secondary)">
          <Maximize2 :size="13" />
          {{ fullscreenChart.title }}
        </span>
        <BaseButton
          size="xs"
          tone="ghost"
          :title="t('canvas.exitFullscreen')"
          @click="fullscreenId = null"
        >
          <X :size="13" />
          {{ t('canvas.exitFullscreen') }}
        </BaseButton>
      </div>
      <div class="min-h-0 flex-1">
        <ChartCard :chart-id="fullscreenChart.id" @fullscreen="toggleFullscreen" />
      </div>
    </div>
  </Teleport>
</template>
