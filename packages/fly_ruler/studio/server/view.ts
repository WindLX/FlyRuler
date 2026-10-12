/** Resolve references against the current catalog before applying a candidate view. */
import { createDataAccess } from "./data.ts";
import { decodeCurveKey, parsePlotView } from "../src/types/view.ts";
import type { PlotContext, PlotResult } from "../src/types/index.ts";

export async function collectContext(
  data: Awaited<ReturnType<typeof createDataAccess>>,
): Promise<PlotContext> {
  const sources = await data.listFiles();
  return {
    roots: [{ id: "test-root", path: data.dataDir, kind: "directory" }],
    sources: await Promise.all(
      sources.map(async (source) => ({
        ...source,
        rootId: "test-root",
        relativePath: source.id,
        path: source.path ?? source.id,
        structure: await data.getStructure(source.id),
      })),
    ),
  };
}
export function resolveView(input: unknown, context: PlotContext): PlotResult {
  const view = parsePlotView(input);
  const warnings: string[] = [];
  const available = new Map(
    context.sources.map((source) => [source.id, source]),
  );
  view.runs = view.runs.filter((run) => {
    const exists = available.get(run.sourceId)?.structure.batches.includes(
      run.batch,
    );
    if (!exists) {
      warnings.push(`Missing trajectory: ${run.sourceId} [${run.batch}]`);
    }
    return exists;
  });
  const runKeys = new Set(
    view.runs.map((run) => JSON.stringify([run.sourceId, run.batch])),
  );
  for (const chart of view.charts) {
    chart.curveStyles = chart.curveStyles.filter((style) => {
      const ref = decodeCurveKey(style.curveKey);
      const exists = runKeys.has(JSON.stringify([ref.sourceId, ref.batch])) &&
        available.get(ref.sourceId)?.structure.columns.includes(ref.column) &&
        !["time", "step", "batch"].includes(ref.column);
      if (!exists) warnings.push(`Missing curve: ${style.curveKey}`);
      return exists;
    });
  }
  if (view.missing === "strict" && warnings.length) {
    throw new Error(warnings.join("\n"));
  }
  return { view, warnings };
}
