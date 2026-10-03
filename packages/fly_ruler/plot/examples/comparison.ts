/**
 * fr-plot script init 生成本文件和相邻 plot-api.ts。
 * 用 fr-plot serve --data-dir <results> --script comparison.ts 打开工作区。
 * 默认导出的函数根据目录上下文生成完整视图；图表属性编辑不会反写此函数；脚本编辑器保存会写回本文件。
 */
import type { PlotScript } from './plot-api.ts'
const createView: PlotScript = (context) => {
  const colors = ['#38BDF8', '#22C55E', '#F59E0B', '#A78BFA']
  // 一个 source + batch 对应一条运行；同一运行在所有图表中使用相同颜色。
  const runs = context.sources.flatMap((source, sourceIndex) =>
    source.structure.batches.map((batch, batchIndex) => ({
      sourceId: source.id,
      batch,
      name: `${source.name} [${batch}]`,
      color: colors[(sourceIndex + batchIndex) % colors.length]!,
      time: { origin: 'raw' as const, offset: 0 },
    })),
  )
  // 选择所有输出列。可改为 filter 显式匹配感兴趣的完整变量路径。
  const columns = [
    ...new Set(context.sources.flatMap((source) => source.structure.columns)),
  ].filter((column) => column.startsWith('y:'))
  // 每个变量一个面板，同一变量的多次运行在该面板叠加。
  return {
    version: 1,
    runs,
    syncCharts: true,
    missing: 'warn',
    maxPoints: 1600,
    charts: columns.map((column, index) => ({
      id: `panel-${index}`,
      title: column,
      x: 0,
      y: index * 4,
      w: 12,
      h: 4,
      linked: true,
      xLabel: 'time (s)',
      yLabel: column,
      legend: true,
      curveStyles: runs.map((run) => ({
        curveKey: JSON.stringify([run.sourceId, run.batch, column]),
        alias: run.name,
        color: run.color,
        linePattern: 'solid' as const,
        lineWidth: 2,
        visible: true,
      })),
    })),
  }
}
export default createView
