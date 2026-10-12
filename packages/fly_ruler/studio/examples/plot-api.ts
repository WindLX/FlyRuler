/** Script modules import these shared public types without reaching into Studio internals. */
import type { PlotContext, PlotView } from '../src/types/index.ts'

export type PlotScript = (context: PlotContext) => PlotView | Promise<PlotView>
