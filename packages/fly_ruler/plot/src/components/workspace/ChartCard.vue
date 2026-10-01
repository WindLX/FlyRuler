<script setup lang="ts">
/**
 * 单张图表卡片：渲染 ECharts 折线图与图例，按需拉取曲线数据、持久化缩放状态，
 * 并提供查看/移除按钮。
 */
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { Eye, EyeOff, LineChart, Trash2 } from 'lucide-vue-next'
import { use } from 'echarts/core'
import { CanvasRenderer } from 'echarts/renderers'
import { LineChart as EchartsLineChart } from 'echarts/charts'
import { DataZoomComponent, GridComponent, TooltipComponent } from 'echarts/components'
import VChart from 'vue-echarts'
import { useI18n } from 'vue-i18n'

import BaseButton from '../base/BaseButton.vue'
import BaseEmptyState from '../base/BaseEmptyState.vue'
import ChartLegend from './ChartLegend.vue'

import { useChartOptionBuilder } from '@/composables/useChartOptionBuilder'
import { useChartSeriesFormatter } from '@/composables/useChartSeriesFormatter'
import { useChartSync } from '@/composables/useChartSync'
import { useSeriesStore } from '@/stores/seriesStore'
import { useUiStore } from '@/stores/uiStore'
import { useChartStore } from '@/stores/chartStore'

use([CanvasRenderer, EchartsLineChart, TooltipComponent, GridComponent, DataZoomComponent])

const props = defineProps<{
  /** 该卡片对应的图表 id。 */
  chartId: string
}>()

const chartStore = useChartStore()
const seriesStore = useSeriesStore()
const uiStore = useUiStore()
const { t } = useI18n()

const chartRef = ref<InstanceType<typeof VChart>>()
const plotRef = ref<HTMLDivElement | null>(null)
const persistZoomTimer = ref<number | null>(null)
const plotReady = ref(false)
const resizeObserver = ref<ResizeObserver | null>(null)
const chart = computed(() => chartStore.charts.find((item) => item.id === props.chartId) ?? null)
const curveStyles = computed(() => chart.value?.curveStyles ?? [])
const hasVisibleSeries = computed(() => curveStyles.value.some((style) => style.visible))
const shouldRenderChart = computed(() => hasVisibleSeries.value && plotReady.value)
const visibleSeriesCount = computed(() => curveStyles.value.filter((style) => style.visible).length)
const rowCountText = computed(() => {
  const counts = curveStyles.value
    .map((style) => seriesStore.getCurveData(style.curveKey)?.points.length ?? 0)
    .filter((count) => count > 0)
  if (counts.length === 0) {
    return t('common.noRows')
  }
  return t('common.rows', { count: Math.max(...counts) })
})

const chartOption = useChartOptionBuilder(
  () => curveStyles.value,
  () => chart.value?.viewState,
)
const { legendItems } = useChartSeriesFormatter(() => curveStyles.value)
useChartSync(
  chartRef,
  computed(() => chartStore.syncCharts),
)

watch(
  () => [seriesStore.refreshVersion, ...curveStyles.value.map((style) => style.curveKey)],
  async () => {
    const curveKeys = curveStyles.value.map((style) => style.curveKey)
    if (curveKeys.length === 0) {
      return
    }
    await seriesStore.ensureCurveData(curveKeys)
  },
  { immediate: true, deep: true },
)

watch(
  () => [
    seriesStore.refreshVersion,
    seriesStore.queryWindow?.start,
    seriesStore.queryWindow?.end,
    seriesStore.maxPoints,
  ],
  async () => {
    if (curveStyles.value.length > 0) {
      await seriesStore.ensureCurveData(curveStyles.value.map((style) => style.curveKey))
    }
  },
)

onMounted(() => {
  const element = plotRef.value
  if (!element) {
    return
  }

  const updatePlotReady = () => {
    plotReady.value = element.clientWidth > 0 && element.clientHeight > 0
  }

  updatePlotReady()
  resizeObserver.value = new ResizeObserver(() => {
    updatePlotReady()
    if (plotReady.value) {
      chartRef.value?.chart?.resize()
    }
  })
  resizeObserver.value.observe(element)
})

onBeforeUnmount(() => {
  if (persistZoomTimer.value !== null) {
    window.clearTimeout(persistZoomTimer.value)
  }
  resizeObserver.value?.disconnect()
})

/** 删除当前图表并提示。 */
function requestRemoveChart() {
  chartStore.removeChart(props.chartId)
  uiStore.pushToast({
    title: t('shell.chartRemoved'),
    tone: 'info',
  })
}

/** 切换右侧检查器：当前图表已选中且面板展开时收起，否则选中本图并展开。 */
function toggleInspector() {
  const isSameChart = chartStore.selectedChartId === props.chartId
  if (isSameChart && uiStore.rightPanelOpen) {
    uiStore.setPanelState('rightPanelOpen', false)
    return
  }

  chartStore.selectChart(props.chartId)
  uiStore.setPanelState('rightPanelOpen', true)
}

/**
 * 缩放事件：去抖 120ms 后把 dataZoom 的起止值写回图表 `viewState`，便于工作区恢复。
 */
function onDataZoom(_event: unknown) {
  const instance = chartRef.value?.chart
  if (!instance) {
    return
  }

  if (persistZoomTimer.value !== null) {
    window.clearTimeout(persistZoomTimer.value)
  }

  persistZoomTimer.value = window.setTimeout(() => {
    const option = instance.getOption()
    const dataZoomEntries = Array.isArray(option.dataZoom) ? option.dataZoom : []
    const zoomState = dataZoomEntries.find((entry): entry is Record<string, unknown> =>
      Boolean(entry && typeof entry === 'object'),
    )

    if (!zoomState) {
      return
    }

    const readNumeric = (value: unknown): number | undefined =>
      typeof value === 'number' && Number.isFinite(value) ? value : undefined

    chartStore.updateChartViewState(props.chartId, {
      zoomStart: readNumeric(zoomState.start),
      zoomEnd: readNumeric(zoomState.end),
      zoomStartValue: readNumeric(zoomState.startValue),
      zoomEndValue: readNumeric(zoomState.endValue),
    })
  }, 120)
}
</script>

<template>
  <article
    class="card-surface chart-card flex h-full flex-col overflow-hidden rounded-lg"
    :class="{ 'chart-card-selected': chartStore.selectedChartId === chartId }"
    @click="chartStore.selectChart(chartId)"
  >
    <header
      class="flex items-center justify-between gap-3 border-b border-(--border-color) bg-(--panel-muted) px-3 py-2"
    >
      <div class="min-w-0">
        <h3 class="truncate text-sm font-semibold text-(--text-primary)">{{ chart?.title }}</h3>
        <p class="mt-0.5 text-xs text-(--text-muted)">
          {{ t('common.curvesCount', { count: visibleSeriesCount }) }} · {{ rowCountText }}
        </p>
      </div>
      <div class="flex shrink-0 items-center gap-1">
        <BaseButton
          size="sm"
          tone="ghost"
          icon-only
          :aria-label="t('chart.inspect')"
          :title="t('chart.inspect')"
          @click.stop="toggleInspector"
        >
          <Eye v-if="uiStore.rightPanelOpen" class="h-4 w-4" />
          <EyeOff v-else class="h-4 w-4" />
        </BaseButton>
        <BaseButton
          size="sm"
          tone="danger"
          icon-only
          :aria-label="t('chart.remove')"
          :title="t('chart.remove')"
          @click.stop="requestRemoveChart"
        >
          <Trash2 class="h-4 w-4" />
        </BaseButton>
      </div>
    </header>

    <div ref="plotRef" class="relative min-h-0 flex-1 bg-(--card-bg) px-1 pt-1 pb-0">
      <v-chart
        v-if="shouldRenderChart"
        ref="chartRef"
        :autoresize="true"
        :option="chartOption"
        class="h-full w-full"
        @datazoom="onDataZoom"
      />
      <BaseEmptyState
        v-else-if="!hasVisibleSeries"
        :title="t('chart.emptyTitle')"
        :description="t('chart.emptyDescription')"
      >
        <template #icon>
          <LineChart class="h-5 w-5 text-(--text-muted)" />
        </template>
      </BaseEmptyState>
    </div>

    <footer class="space-y-2 border-t border-(--border-color) bg-(--panel-muted) px-3 py-2">
      <ChartLegend :items="legendItems" />
    </footer>
  </article>
</template>
