/**
 * 图表 store 的回归测试：多选语义与「加入选中图表」的返回值。
 *
 * 这是新交互（先选中图表、再点变量加入）的核心状态机，因此单独固定。
 */
import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it } from 'vitest'

import { useChartStore } from '@/stores/chartStore'
import { createCurveKey } from '@/utils/workspace'

describe('chart selection', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
  })

  it('selects a newly created chart automatically', () => {
    const charts = useChartStore()
    const first = charts.addChart()
    const second = charts.addChart()

    expect(charts.selectionCount).toBe(1)
    expect(charts.selectedChart?.id).toBe(second)
    expect(charts.charts.map((chart) => chart.id)).toEqual([first, second])
  })

  it('supports additive selection and single selection', () => {
    const charts = useChartStore()
    const first = charts.addChart()
    const second = charts.addChart()

    charts.selectChart(first)
    charts.selectChart(second, { additive: true })
    expect(charts.selectionCount).toBe(2)

    charts.selectChart(second)
    expect(charts.selectionCount).toBe(1)
    expect(charts.selectedChart?.id).toBe(second)

    charts.selectChart(first, { additive: true })
    expect(charts.selectionCount).toBe(2)

    charts.clearSelection()
    expect(charts.selectionCount).toBe(0)
  })

  it('adds curves to every selected chart and reports skips', () => {
    const charts = useChartStore()
    const first = charts.addChart()
    const second = charts.addChart()
    charts.selectChart(first)
    charts.selectChart(second, { additive: true })

    const position = createCurveKey('a/run.parquet', 0, 'y:position')
    const velocity = createCurveKey('a/run.parquet', 0, 'y:velocity')

    const result = charts.addCurvesToSelected([position, velocity])
    expect(result.addedTo).toEqual([first, second])
    expect(result.skipped).toBe(0)
    expect(charts.charts[0]!.curveStyles).toHaveLength(2)
    expect(charts.charts[1]!.curveStyles).toHaveLength(2)

    const again = charts.addCurvesToSelected([position])
    expect(again.addedTo).toEqual([])
    expect(again.skipped).toBe(2)
  })

  it('returns nothing to do when no chart is selected', () => {
    const charts = useChartStore()
    charts.addChart()
    charts.clearSelection()

    const result = charts.addCurvesToSelected([createCurveKey('a/run.parquet', 0, 'y:position')])
    expect(result).toEqual({ addedTo: [], skipped: 1 })
    expect(charts.charts[0]!.curveStyles).toHaveLength(0)
  })

  it('drops removed charts from the selection', () => {
    const charts = useChartStore()
    const first = charts.addChart()
    const second = charts.addChart()
    charts.selectChart(first)
    charts.selectChart(second, { additive: true })

    charts.removeChart(second)
    expect(charts.selectionCount).toBe(1)
    expect(charts.selectedChart?.id).toBe(first)
  })
})
