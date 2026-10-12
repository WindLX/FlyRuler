<script setup lang="ts">
import { computed, defineComponent, h, onBeforeUnmount, onMounted, ref, type PropType } from 'vue'
import { GridStack, type GridStackOptions } from 'gridstack/dist/vue'
import 'gridstack/dist/gridstack.css'
import ChartCard from './ChartCard.vue'
import { useChartStore } from '@/stores/chartStore'
import { useI18n } from 'vue-i18n'
import type { ChartModel, LayoutItem } from '@/types'
import { Maximize2, X } from 'lucide-vue-next'

const charts = useChartStore()
const { t } = useI18n()
const emit = defineEmits<{ createPage: [view: import('@/types').PlotView] }>()
const presets = [
  [1, 1],
  [1, 2],
  [2, 1],
  [2, 2],
  [2, 3],
  [3, 3],
] as const
const fullscreenId = ref<string | null>(null)
const fullscreenChart = computed(
  () => charts.charts.find((chart) => chart.id === fullscreenId.value) ?? null,
)
function toggleFullscreen(chartId: string) {
  fullscreenId.value = fullscreenId.value === chartId ? null : chartId
}
function onKeydown(event: KeyboardEvent) {
  if (event.key === 'Escape') fullscreenId.value = null
}
onMounted(() => window.addEventListener('keydown', onKeydown))
onBeforeUnmount(() => window.removeEventListener('keydown', onKeydown))
const ChartWidget = defineComponent({
  props: {
    chartId: { type: String, required: true },
    onFullscreen: { type: Function as PropType<(chartId: string) => void>, required: true },
  },
  setup: (props) => () =>
    h(ChartCard, { chartId: props.chartId, onFullscreen: props.onFullscreen }),
})
const components = { ChartWidget }
const options = computed<GridStackOptions>(() => ({
  column: 12,
  cellHeight: 80,
  margin: 6,
  float: true,
  draggable: {
    handle: '.chart-heading',
    cancel: '.chart-heading button, .chart-legend, .echarts, canvas',
  },
  resizable: { handles: 'se, sw, ne, nw, e, w, n, s' },
  children: charts.charts.map((chart) => ({
    id: chart.id,
    x: chart.x,
    y: chart.y,
    w: chart.w,
    h: chart.h,
    minW: 4,
    minH: 4,
    component: 'ChartWidget',
    props: { chartId: chart.id, onFullscreen: toggleFullscreen },
  })),
}))
const componentMap = components
const lastLayout = ref('')
function changed(
  _event: Event,
  items: Array<{ id?: string; x?: number; y?: number; w?: number; h?: number }>,
) {
  const key = JSON.stringify(items.map(({ id, x, y, w, h }) => [id, x, y, w, h]))
  if (key === lastLayout.value) return
  lastLayout.value = key
  charts.updateLayout(
    items
      .filter((item): item is { id: string; x: number; y: number; w: number; h: number } =>
        Boolean(
          item.id &&
          item.x !== undefined &&
          item.y !== undefined &&
          item.w !== undefined &&
          item.h !== undefined,
        ),
      )
      .map(
        (item) =>
          ({
            i: item.id,
            x: item.x,
            y: item.y,
            w: item.w,
            h: item.h,
            minW: 4,
            minH: 4,
          }) satisfies LayoutItem,
      ),
  )
}
function newPreset(rows: number, columns: number) {
  const slots: ChartModel[] = []
  const cellW = Math.floor(12 / columns)
  for (let row = 0; row < rows; row++)
    for (let column = 0; column < columns; column++) {
      const id = crypto.randomUUID()
      slots.push({
        id,
        title: `Chart ${slots.length + 1}`,
        x: column * cellW,
        y: row * 4,
        w: cellW,
        h: 4,
        curveStyles: [],
        viewState: {},
        linked: true,
        xLabel: 'time (s)',
        yLabel: '',
        legend: true,
      })
    }
  emit('createPage', {
    version: 1,
    runs: [],
    charts: slots,
    syncCharts: true,
    maxPoints: 1600,
    missing: 'warn',
  })
}
</script>

<template>
  <section class="plot-canvas">
    <header class="canvas-toolbar">
      <span>{{ t('studio.layout') }}</span>
      <div>
        <button
          v-for="([rows, columns], index) in presets"
          :key="index"
          :aria-label="t('studio.chartPreset', { rows, columns })"
          @click="newPreset(rows, columns)"
        >
          {{ t('studio.chartPreset', { rows, columns }) }}
        </button>
      </div>
    </header>
    <GridStack :options="options" :components="componentMap" @change="changed" />
    <Teleport to="body">
      <section
        v-if="fullscreenChart"
        class="fullscreen-view"
        role="dialog"
        aria-modal="true"
        :aria-label="t('canvas.fullscreen')"
      >
        <header>
          <span><Maximize2 :size="14" />{{ fullscreenChart.title }}</span
          ><button :title="t('canvas.exitFullscreen')" @click="fullscreenId = null">
            <X :size="14" />{{ t('canvas.exitFullscreen') }}
          </button>
        </header>
        <div class="fullscreen-chart">
          <ChartCard :chart-id="fullscreenChart.id" @fullscreen="toggleFullscreen" />
        </div>
      </section>
    </Teleport>
  </section>
</template>

<style scoped>
.plot-canvas {
  height: 100%;
  min-height: 0;
  overflow: auto;
}
.canvas-toolbar {
  height: 34px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 0 8px;
  color: var(--text-secondary);
  font-size: 11px;
}
.canvas-toolbar div {
  display: flex;
  gap: 3px;
}
.canvas-toolbar button {
  padding: 3px 7px;
  border: 1px solid var(--border);
  border-radius: 4px;
  background: transparent;
  color: inherit;
  cursor: pointer;
}
.plot-canvas :deep(.grid-stack) {
  min-height: 0;
}
.plot-canvas :deep(.grid-stack-item-content) {
  overflow: hidden;
}
.plot-canvas :deep(.ui-resizable-handle) {
  display: block !important;
  opacity: 0.7;
  width: 12px;
  height: 12px;
}
.plot-canvas :deep(.ui-resizable-se) {
  right: 2px;
  bottom: 2px;
}
.fullscreen-view {
  position: fixed;
  inset: 0;
  z-index: 1000;
  display: flex;
  flex-direction: column;
  gap: 6px;
  background: var(--shell-bg);
  padding: 8px;
  color: var(--text-primary);
}
.fullscreen-view > header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  min-height: 30px;
}
.fullscreen-view > header span,
.fullscreen-view > header button {
  display: flex;
  align-items: center;
  gap: 6px;
}
.fullscreen-view > header button {
  border: 1px solid var(--border);
  border-radius: 4px;
  background: transparent;
  color: inherit;
  padding: 4px 8px;
}
.fullscreen-chart {
  min-height: 0;
  flex: 1;
}
</style>
