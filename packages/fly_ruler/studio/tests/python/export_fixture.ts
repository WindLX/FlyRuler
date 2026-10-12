/** Deterministic full-data export fixture for Python runtime regression. */
import { join } from "@std/path";
import { DuckDBConnection } from "@duckdb/node-api";
import { createDataAccess } from "../../server/data.ts";
import { collectContext } from "../../server/view.ts";
import { exportPython } from "../../server/export.ts";
import { sampleView } from "../server/fixtures.ts";

const root = Deno.args[0];
const directory = join(root, "original", "nested");
await Deno.mkdir(directory, { recursive: true });
const mirrorDirectory = join(root, "mirror", "nested");
await Deno.mkdir(mirrorDirectory, { recursive: true });
const db = await DuckDBConnection.create();
await db.run(
  `copy (select 0 as batch, i as step, 10 + i * 0.001 as time, i * 0.01 as "y:position", i * -0.001 as "y:velocity" from range(5000) t(i)) to '${
    join(directory, "run.parquet").replaceAll("'", "''")
  }' (format parquet)`,
);
db.closeSync();
const parquetPath = join(directory, "run.parquet");
const mirrorPath = join(mirrorDirectory, "run.parquet");
await Deno.copyFile(parquetPath, mirrorPath);
const data = await createDataAccess(
  join(root, "original"),
  new Map([["nested/run.parquet", parquetPath], [
    "mirror/nested/run.parquet",
    mirrorPath,
  ]]),
);
try {
  const context = await collectContext(data);
  const view = sampleView("nested/run.parquet");
  view.charts[0].viewState = { zoomStartValue: 10.8, zoomEndValue: 15.8 };
  const dual = structuredClone(view);
  dual.charts[0].yRightLabel = "Right axis";
  dual.charts[0].yRightMin = -10;
  dual.charts[0].yRightMax = 10;
  dual.charts[0].curveStyles.push({
    ...dual.charts[0].curveStyles[0],
    axis: "right",
    alias: "Right",
    curveKey: JSON.stringify(["nested/run.parquet", 0, "y:velocity"]),
  });
  await exportPython(view, context, join(root, "relative"), false);
  await exportPython(dual, context, join(root, "dual"), false);
  const multi = structuredClone(view);
  multi.runs.push({
    ...multi.runs[0],
    sourceId: "mirror/nested/run.parquet",
    name: "Mirror",
    color: "#22C55E",
  });
  multi.charts[0].curveStyles.push({
    ...multi.charts[0].curveStyles[0],
    curveKey: JSON.stringify(["mirror/nested/run.parquet", 0, "y:position"]),
    alias: "Mirror",
    color: "#22C55E",
  });
  await exportPython(multi, context, join(root, "multi"), true);
  await exportPython(view, context, join(root, "portable"), true);
  for (const origin of ["raw", "start"] as const) {
    const changed = structuredClone(view);
    changed.runs[0].time = { origin, offset: 2 };
    await exportPython(changed, context, join(root, origin), false);
  }
} finally {
  await data.close();
}
