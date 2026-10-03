/** Download plot-api.ts alongside this file. Run fr-plot serve --script comparison.ts. */
import type { PlotScript } from '../src/types/index.ts'
const createView: PlotScript = (context) => {
  const colors = ['#38BDF8', '#22C55E', '#F59E0B', '#A78BFA']
  const runs = context.sources.flatMap((source, sourceIndex) =>
    source.structure.batches.map((batch, batchIndex) => ({
      sourceId: source.id,
      batch,
      name: `${source.name} [${batch}]`,
      color: colors[(sourceIndex + batchIndex) % colors.length]!,
      time: { origin: 'raw' as const, offset: 0 },
    })),
  )
  const columns = [
    ...new Set(context.sources.flatMap((source) => source.structure.columns)),
  ].filter((column) => column.startsWith('y:'))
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
