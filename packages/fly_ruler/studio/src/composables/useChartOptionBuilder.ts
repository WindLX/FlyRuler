/**
 * 把曲线样式与缩放状态编译成 ECharts option（XY 折线、十字准星 tooltip、双向 dataZoom）。
 */
import { computed } from 'vue'
import type { EChartsOption, LineSeriesOption } from 'echarts'

import { translate } from '@/i18n'
import type { ChartCurveStyle, ChartViewState, ChartModel } from '@/types'
import { formatNumericValue } from '@/utils/format'
import { useCatalogStore } from '@/stores/catalogStore'
import { useUiStore } from '@/stores/uiStore'
import { useSeriesStore } from '@/stores/seriesStore'

/**
 * 构建图表 option 的 computed。
 *
 * @param curveStyles 返回当前图表曲线样式的 getter（响应式求值）。
 * @param viewState 返回当前缩放状态的 getter。
 * @returns 随数据与样式变化的 `EChartsOption`；不可见或未加载的曲线会被跳过。
 */
export function useChartOptionBuilder(
  curveStyles: () => ChartCurveStyle[],
  viewState: () => ChartViewState | undefined,
  panel: () => ChartModel | null,
) {
  const seriesStore = useSeriesStore()
  const catalog = useCatalogStore()
  const ui = useUiStore()

  return computed(() => {
    // CSS token 是配色事实源；显式读取主题让 canvas option 在切换时重算。
    void ui.theme
    const tokens = getComputedStyle(document.documentElement)
    const foreground = tokens.getPropertyValue('--text-secondary').trim()
    const border = tokens.getPropertyValue('--border-color').trim()
    const currentViewState = viewState()
    const currentPanel = panel()
    const series: LineSeriesOption[] = curveStyles()
      .filter((style) => style.visible)
      .flatMap((style) => {
        const curveRef = seriesStore.registry[style.curveKey]
        const curveData = seriesStore.getCurveData(style.curveKey)
        if (!curveRef || !curveData) return []
        const run = seriesStore.runs.find(
          (run) => run.sourceId === curveRef.sourceId && run.batch === curveRef.batch,
        )
        if (!run) throw new Error(`Curve has no trajectory: ${style.curveKey}`)
        const rule = run.time
        const anchor =
          rule.origin === 'event'
            ? rule.eventTime
            : rule.origin === 'start'
              ? catalog.loadedSources[curveRef.sourceId]!.structure.batchStarts[
                  String(curveRef.batch)
                ]!
              : 0

        return [
          {
            name: style.alias || `${run.name} · ${curveRef.column}`,
            type: 'line',
            yAxisIndex: style.axis === 'right' ? 1 : 0,
            data: curveData.points.map(([time, value]) => [time - anchor + rule.offset, value]),
            showSymbol: false,
            sampling: 'lttb',
            smooth: false,
            lineStyle: {
              width: style.lineWidth,
              type:
                style.linePattern === 'dotted'
                  ? 'dotted'
                  : style.linePattern === 'dashed'
                    ? 'dashed'
                    : 'solid',
            },
            color: style.color,
          } satisfies LineSeriesOption,
        ]
      })

    const hasRightAxis = curveStyles().some((style) => style.visible && style.axis === 'right')
    const option: EChartsOption = {
      legend: {
        selectedMode: false,
        show: currentPanel?.legend !== false,
        bottom: 4,
        textStyle: { fontSize: 12, color: foreground },
      },
      animation: false,
      textStyle: { color: foreground },
      grid: {
        top: 16,
        right: 15,
        bottom: currentPanel?.legend !== false ? 70 : 48,
        left: 5,
        containLabel: true,
      },
      tooltip: {
        trigger: 'axis',
        renderMode: 'html',
        backgroundColor: 'var(--card-bg)',
        borderColor: 'var(--border-color)',
        textStyle: { color: 'var(--text-primary)' },
        axisPointer: {
          type: 'cross',
          label: {
            backgroundColor: 'rgba(15, 23, 42, 0.88)',
            formatter: (params: unknown) =>
              formatNumericValue(Number((params as { value?: unknown } | null)?.value ?? 0)),
          },
        },
        formatter: (params: unknown) => {
          const rows = Array.isArray(params) ? params : []
          if (rows.length === 0) {
            return ''
          }

          const axisValue = (rows[0] as { axisValue?: number }).axisValue ?? 0
          const header = `<div class="chart-tooltip-time">${formatNumericValue(axisValue)}</div>`
          const body = rows
            .map((entry) => {
              const item = entry as {
                seriesName?: string
                color?: string
                value?: [number, number]
              }
              const value = Array.isArray(item.value) ? item.value[1] : 0
              return [
                '<div class="chart-tooltip-row">',
                `<span class="chart-tooltip-swatch" style="background:${item.color ?? '#38BDF8'}"></span>`,
                `<span class="chart-tooltip-label">${item.seriesName ?? translate('common.series')}</span>`,
                `<strong class="chart-tooltip-value">${formatNumericValue(value)}</strong>`,
                '</div>',
              ].join('')
            })
            .join('')
          return `<div class="chart-tooltip">${header}${body}</div>`
        },
      },
      xAxis: {
        type: 'value',
        name: currentPanel?.xLabel,
        nameLocation: 'middle',
        nameGap: 28,
        axisPointer: { show: true },
        axisLabel: {
          formatter: (value: number) => formatNumericValue(value),
          color: foreground,
        },
        splitLine: {
          lineStyle: {
            color: border,
          },
        },
      },
      yAxis: [
        {
          type: 'value',
          name: currentPanel?.yLabel,
          min: currentPanel?.yMin,
          max: currentPanel?.yMax,
          scale: true,
          axisLabel: { formatter: formatNumericValue, color: foreground },
          splitLine: { lineStyle: { color: border } },
        },
        {
          type: 'value',
          position: 'right',
          show: hasRightAxis,
          name: currentPanel?.yRightLabel,
          min: currentPanel?.yRightMin,
          max: currentPanel?.yRightMax,
          scale: true,
          axisLabel: { formatter: formatNumericValue, color: foreground },
          splitLine: { show: false },
        },
      ],
      dataZoom: [
        {
          type: 'inside',
          zoomOnMouseWheel: true,
          moveOnMouseMove: true,
          startValue: currentViewState?.zoomStartValue ?? undefined,
          endValue: currentViewState?.zoomEndValue ?? undefined,
        },
      ],
      series,
    }

    return option
  })
}
