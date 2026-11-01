<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, shallowRef, watch } from 'vue'
import { use } from 'echarts/core'
import type { EChartsOption } from 'echarts'
import { CanvasRenderer } from 'echarts/renderers'
import { LineChart } from 'echarts/charts'
import {
  GridComponent,
  TooltipComponent,
  LegendComponent,
  DataZoomComponent,
} from 'echarts/components'
import VChart from 'vue-echarts'
import type { PanelConfig, Range } from '@/types'
import { series } from '@/api'
import { dataBounds, viewRange } from '@/axes'
import { useView } from '@/stores/view'
import { t, locale } from '@/i18n'
use([
  CanvasRenderer,
  LineChart,
  GridComponent,
  TooltipComponent,
  LegendComponent,
  DataZoomComponent,
])
const props = defineProps<{ panel: PanelConfig }>()
const store = useView(),
  host = shallowRef<HTMLElement | null>(null),
  width = shallowRef(900)
const values = shallowRef<Record<string, [number, number][]>>({})
const loading = shallowRef(false)
const chart = shallowRef<InstanceType<typeof VChart> | null>(null)
const domain = computed(() => dataBounds(props.panel, store.data?.curves ?? {}))
const range = computed<Range>(() =>
  viewRange(props.panel, store.data?.curves ?? {}, store.ranges[props.panel.id] ?? null),
)
const axisError = computed(() => {
  if (props.panel.x_scale !== 'log') return ''
  if ([props.panel.x_min, props.panel.x_max].some((limit) => limit !== null && limit <= 0))
    return t('positiveLimits')
  if (!domain.value || (store.ranges[props.panel.id] && !range.value)) return t('noPositiveX')
  return ''
})
const ids = computed(() =>
  props.panel.curves.filter((id) => store.data?.presentation.curves[id]?.visible),
)
let observer: ResizeObserver | undefined
onMounted(() => {
  observer = new ResizeObserver((entries) => {
    width.value = entries[0]?.contentRect.width ?? 900
  })
  if (host.value) observer.observe(host.value)
})
onBeforeUnmount(() => observer?.disconnect())
watch(
  [ids, range, width],
  (_value, _old, onCleanup) => {
    const controller = new AbortController()
    onCleanup(() => controller.abort())
    const timer = setTimeout(async () => {
      loading.value = true
      try {
        const entries = await Promise.all(
          ids.value.map(
            async (id) =>
              [id, await series(id, width.value, range.value, controller.signal)] as const,
          ),
        )
        if (!controller.signal.aborted) values.value = Object.fromEntries(entries)
      } catch (e) {
        if (!controller.signal.aborted) store.error = String(e)
      } finally {
        if (!controller.signal.aborted) loading.value = false
      }
    }, 90)
    onCleanup(() => {
      clearTimeout(timer)
      controller.abort()
    })
  },
  { immediate: true },
)
const bounds = computed<Range>(() => {
  if (axisError.value || !domain.value) return null
  const [low, high] = domain.value
  return [
    Math.min(low, props.panel.x_min ?? low, range.value?.[0] ?? low),
    Math.max(high, props.panel.x_max ?? high, range.value?.[1] ?? high),
  ]
})
const option = computed<EChartsOption>(() => {
  void locale.value
  const styles = store.data?.presentation.curves ?? {}
  if (!bounds.value) return {}
  return {
    animation: false,
    color: props.panel.curves.map((id) => styles[id]!.color),
    grid: { left: 65, right: 65, top: 56, bottom: 65 },
    tooltip: {
      trigger: 'axis',
      axisPointer: { type: 'cross' },
      renderMode: 'richText',
      formatter: (params) =>
        (Array.isArray(params) ? params : [params])
          .map((item) => {
            const label = styles[String(item.seriesId)]?.label ?? item.seriesName ?? ''
            const value = Array.isArray(item.value) ? item.value.join(', ') : String(item.value)
            return `${label}: ${value}`
          })
          .join('\n'),
    },
    legend: {
      show: props.panel.legend,
      top: 0,
      formatter: (id: string) => styles[id]?.label ?? id,
      selected: Object.fromEntries(props.panel.curves.map((id) => [id, styles[id]!.visible])),
    },
    xAxis: {
      type: props.panel.x_scale === 'log' ? 'log' : 'value',
      name: props.panel.x_label,
      nameLocation: 'middle',
      nameGap: 32,
      min: bounds.value[0],
      max: bounds.value[1],
    },
    yAxis: [
      {
        type: props.panel.y_scale === 'log' ? 'log' : 'value',
        name: props.panel.y_label,
        min: props.panel.y_min ?? undefined,
        max: props.panel.y_max ?? undefined,
      },
      {
        type: 'value',
        name: props.panel.right_label,
        min: props.panel.right_min ?? undefined,
        max: props.panel.right_max ?? undefined,
        splitLine: { show: false },
      },
    ],
    dataZoom: [
      {
        type: 'inside',
        filterMode: 'none',
        startValue: range.value?.[0] ?? bounds.value[0],
        endValue: range.value?.[1] ?? bounds.value[1],
      },
      {
        type: 'slider',
        filterMode: 'none',
        height: 16,
        bottom: 4,
        startValue: range.value?.[0] ?? bounds.value[0],
        endValue: range.value?.[1] ?? bounds.value[1],
      },
    ],
    series: props.panel.curves.map((id) => {
      const style = styles[id]!
      return {
        id,
        name: id,
        type: 'line',
        triggerLineEvent: true,
        data: style.visible
          ? (values.value[id] ?? []).map(([x, y]) =>
              Number.isFinite(x) && Number.isFinite(y) && (props.panel.x_scale !== 'log' || x > 0)
                ? [x, y]
                : [null, null],
            )
          : [],
        connectNulls: false,
        showSymbol: style.marker,
        symbolSize: 5,
        step: style.step ?? false,
        yAxisIndex: style.axis === 'right' ? 1 : 0,
        lineStyle: { color: style.color, width: style.width, type: style.line },
        itemStyle: { color: style.color },
      }
    }),
  }
})
interface ZoomEvent {
  start?: number
  end?: number
  batch?: ZoomEvent[]
}
function zoom(event: ZoomEvent) {
  const value = event.batch?.[0] ?? event
  if (value.start === undefined || value.end === undefined) return
  if (!bounds.value) return
  const low = bounds.value[0]!,
    span = bounds.value[1]! - low
  if (span <= 0) return
  store.zoom(props.panel, [low + (span * value.start) / 100, low + (span * value.end) / 100])
}
function legend(event: { selected: Record<string, boolean> }) {
  for (const id of props.panel.curves) {
    const style = store.data?.presentation.curves[id]
    if (style) style.visible = event.selected[id] ?? true
  }
}
function point(event: { seriesId?: string }) {
  if (event.seriesId) {
    store.selectedCurve = event.seriesId
    store.selectedPanel = props.panel.id
  }
}
function probe(event: { offsetX: number; offsetY: number }) {
  const id = store.selectedCurve
  if (!chart.value || !ids.value.includes(id)) return
  const pixel = [event.offsetX, event.offsetY]
  if (!chart.value.containPixel({ gridIndex: 0 }, pixel)) return
  const value = chart.value.convertFromPixel({ seriesId: id }, pixel)
  if (
    Array.isArray(value) &&
    typeof value[0] === 'number' &&
    typeof value[1] === 'number' &&
    value.every(Number.isFinite)
  )
    void store.sample(id, value[0], value[1])
}
</script>
<template>
  <section
    ref="host"
    class="plot-panel"
    :class="{ active: store.selectedPanel === panel.id }"
    @click="store.selectedPanel = panel.id"
  >
    <header>
      <div>
        <span class="panel-id">{{ panel.id }}</span>
        <h2>{{ panel.title || panel.id }}</h2>
      </div>
      <span v-if="loading" class="loading">···</span
      ><button :title="t('reset')" @click.stop="store.zoom(panel, null)">↺</button>
    </header>
    <p v-if="axisError" role="alert" class="muted">{{ axisError }}</p>
    <VChart
      v-else
      ref="chart"
      :option="option"
      :style="{ height: `${panel.height - 62}px` }"
      autoresize
      @datazoom="zoom"
      @legendselectchanged="legend"
      @click="point"
      @zr:click="probe"
    />
  </section>
</template>
