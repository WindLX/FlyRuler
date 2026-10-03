<script setup lang="ts">
/**
 * 单张图表卡片：渲染 ECharts 折线图与图例，按需拉取曲线数据、持久化缩放状态，
 * 并提供同步、检视、全屏与删除操作。
 *
 * 选中态分三档：默认（悬停浅底）、选中（共享主色描边）、编辑中（本图正在右栏编辑）。
 */
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { Eye, Link2, LineChart, Maximize2, Trash2, Unlink } from 'lucide-vue-next'
import { use } from 'echarts/core'
import { CanvasRenderer } from 'echarts/renderers'
import { LineChart as EchartsLineChart } from 'echarts/charts'
import {
  DataZoomComponent,
  GridComponent,
  TooltipComponent,
  LegendComponent,
  AxisPointerComponent,
} from 'echarts/components'
import VChart from 'vue-echarts'
import { useI18n } from 'vue-i18n'

import { BaseButton, BaseEmptyState, highlightClass } from '@ui'
import ChartLegend from './ChartLegend.vue'

import { useChartOptionBuilder } from '@/composables/useChartOptionBuilder'
import { useChartSeriesFormatter } from '@/composables/useChartSeriesFormatter'
import { useChartSync } from '@/composables/useChartSync'
import { useSeriesStore } from '@/stores/seriesStore'
import { useUiStore } from '@/stores/uiStore'
import { useChartStore } from '@/stores/chartStore'
import { requestRemoveChart } from '@/utils/dialog'

use([
  CanvasRenderer,
  EchartsLineChart,
  TooltipComponent,
  GridComponent,
  DataZoomComponent,
  LegendComponent,
  AxisPointerComponent,
])

const props = defineProps<{
  /** 该卡片对应的图表 id。 */
  chartId: string
}>()

const emit = defineEmits<{
  /** 请求切换全屏：参数为本图 id。 */
  fullscreen: [chartId: string]
}>()

const chartStore = useChartStore()
const seriesStore = useSeriesStore()
const uiStore = useUiStore()
const { t } = useI18n()

const chartRef = ref<InstanceType<typeof VChart>>()
const plotRef = ref<HTMLDivElement | null>(null)
const persistZoomTimer = ref<number | null>(null)
const pulseTimer = ref<number | null>(null)
const pulsing = ref(false)
const plotReady = ref(false)
const resizeObserver = ref<ResizeObserver | null>(null)
const chart = computed(() => chartStore.charts.find((item) => item.id === props.chartId) ?? null)
const curveStyles = computed(() => chart.value?.curveStyles ?? [])
const hasVisibleSeries = computed(() => curveStyles.value.some((style) => style.visible))
const shouldRenderChart = computed(() => hasVisibleSeries.value && plotReady.value)
const visibleSeriesCount = computed(() => curveStyles.value.filter((style) => style.visible).length)
const isSelected = computed(() => chartStore.isSelected(props.chartId))
const isEditing = computed(() => isSelected.value && uiStore.rightPanelOpen)
const isLinked = computed(() => chart.value?.linked !== false)

/**
 * 卡片的选中/编辑样式。
 *
 * 选中使用共享 UI 层的主色描边，编辑中额外加一圈更柔和的光环以便区分。
 */
const cardClass = computed(() => {
  if (isEditing.value) {
    return 'border-(--accent-strong) ring-2 ring-(--accent-halo) shadow-(--shadow-elevated)'
  }
  if (isSelected.value) {
    return highlightClass(true)
  }
  return 'border-(--border-color) hover:border-(--border-strong) hover:bg-(--card-bg-soft)'
})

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
  () => chart.value,
)
const { legendItems } = useChartSeriesFormatter(() => curveStyles.value)
useChartSync(chartRef, () => chartStore.syncCharts && chart.value?.linked !== false)

watch(
  () => [seriesStore.refreshVersion, ...curveStyles.value.map((style) => style.curveKey)],
  async () => {
    const curveKeys = curveStyles.value.map((style) => style.curveKey)
    if (curveKeys.length === 0) {
      return
    }
    try {
      await seriesStore.ensureCurveData(curveKeys)
    } catch {
      /* error is displayed by the card */
    }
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
      try {
        await seriesStore.ensureCurveData(curveStyles.value.map((style) => style.curveKey))
      } catch {
        /* error is displayed by the card */
      }
    }
  },
)

watch(
  () => chartStore.pulseCountOf(props.chartId),
  (count) => {
    if (count <= 0) return
    pulsing.value = false
    window.requestAnimationFrame(() => {
      pulsing.value = true
    })
    if (pulseTimer.value !== null) {
      window.clearTimeout(pulseTimer.value)
    }
    pulseTimer.value = window.setTimeout(() => {
      pulsing.value = false
    }, 800)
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
  if (pulseTimer.value !== null) {
    window.clearTimeout(pulseTimer.value)
  }
  resizeObserver.value?.disconnect()
})

/**
 * 点击卡片：普通点击单选，Ctrl/Cmd 点击叠加多选。
 *
 * @param event 鼠标事件，用于读取修饰键。
 */
function onCardClick(event: MouseEvent): void {
  chartStore.selectChart(props.chartId, {
    additive: event.metaKey || event.ctrlKey,
  })
}

/** 请求删除当前图表：交给外壳的确认对话框执行。 */
function requestRemove(): void {
  requestRemoveChart(uiStore, props.chartId, chart.value?.title ?? props.chartId)
}

/** 切换右侧检查器：当前图表已选中且面板展开时收起，否则选中本图并展开。 */
function toggleInspector(): void {
  if (isSelected.value && uiStore.rightPanelOpen) {
    uiStore.setRightPanelOpen(false)
    return
  }

  chartStore.selectChart(props.chartId)
  uiStore.setRightPanelOpen(true)
}

/** 切换本图是否参与多图联动（`linked` 是图表自身的字段，不是缩放状态）。 */
function toggleLinked(): void {
  chartStore.updatePanel(props.chartId, { linked: !isLinked.value })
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
      zoomStartValue: readNumeric(zoomState.startValue),
      zoomEndValue: readNumeric(zoomState.endValue),
    })
  }, 120)
}
</script>

<template>
  <article
    class="chart-card flex h-full flex-col overflow-hidden rounded-md border bg-(--card-bg) transition-colors"
    :class="[cardClass, { 'chart-card-pulse': pulsing }]"
    @click="onCardClick"
  >
    <header
      class="flex items-center justify-between gap-2 border-b border-(--border-color) bg-(--card-bg-soft) px-2 py-1.5"
    >
      <div class="min-w-0">
        <h3 class="truncate text-[11px] font-semibold text-(--text-primary)">
          {{ chart?.title }}
        </h3>
        <p class="mt-0.5 truncate text-[10px] text-(--text-muted)">
          {{ t('common.curvesCount', { count: visibleSeriesCount }) }} · {{ rowCountText }}
        </p>
      </div>
      <div class="flex shrink-0 items-center gap-0.5">
        <BaseButton
          size="xs"
          icon-only
          :tone="isLinked ? 'primary' : 'ghost'"
          :aria-label="isLinked ? t('chart.linked') : t('chart.unlinked')"
          :title="isLinked ? t('chart.linked') : t('chart.unlinked')"
          @click.stop="toggleLinked"
        >
          <Link2 v-if="isLinked" :size="12" />
          <Unlink v-else :size="12" />
        </BaseButton>
        <BaseButton
          size="xs"
          icon-only
          tone="ghost"
          :aria-label="t('chart.inspect')"
          :title="t('chart.inspect')"
          @click.stop="toggleInspector"
        >
          <Eye :size="12" />
        </BaseButton>
        <BaseButton
          size="xs"
          icon-only
          tone="ghost"
          :aria-label="t('canvas.fullscreen')"
          :title="t('canvas.fullscreen')"
          @click.stop="emit('fullscreen', chartId)"
        >
          <Maximize2 :size="12" />
        </BaseButton>
        <BaseButton
          size="xs"
          icon-only
          tone="danger"
          :aria-label="t('chart.remove')"
          :title="t('chart.remove')"
          @click.stop="requestRemove"
        >
          <Trash2 :size="12" />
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
        :description="t('chart.addCurveHint')"
      >
        <template #icon>
          <LineChart class="text-(--text-muted)" :size="20" />
        </template>
      </BaseEmptyState>
    </div>

    <footer class="space-y-1.5 border-t border-(--border-color) bg-(--card-bg-soft) px-2 py-1.5">
      <p v-if="seriesStore.error" class="text-[10px] text-(--danger)">{{ seriesStore.error }}</p>
      <ChartLegend v-if="chart?.legend !== false" :items="legendItems" />
    </footer>
  </article>
</template>
