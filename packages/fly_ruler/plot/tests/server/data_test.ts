import { assert, assertEquals } from "@std/assert";
import { join } from "@std/path";
import { DuckDBConnection } from "@duckdb/node-api";
import { createPlotApplication } from "../../server/app.ts";
import { DEFAULT_MAX_POINTS } from "../../src/types/index.ts";

Deno.test("POST /api/data downsamples with the shared default max points", async () => {
  const tmpDir = await Deno.makeTempDir({ prefix: "fly-ruler-data-test-" });
  const dataDir = join(tmpDir, "data");
  await Deno.mkdir(dataDir);

  // 总行数明显大于默认降采样上限，确保走的是默认值而不是请求里的显式值
  const totalRows = DEFAULT_MAX_POINTS * 4 + 1;
  const parquetPath = join(dataDir, "downsample.parquet");

  const connection = await DuckDBConnection.create();
  await connection.run(
    `copy (
       select 0 as batch, i as step, i * 0.01 as time, i * 1.0 as "x:plant.x[0]"
       from range(${totalRows}) t(i)
     ) to '${parquetPath}' (format parquet)`,
  );
  connection.closeSync();

  const { app, close } = await createPlotApplication({
    dataDir,
    rootDir: tmpDir,
    host: "127.0.0.1",
    port: 0,
  });

  const res = await app.fetch(
    new Request("http://localhost/api/data", {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({
        filename: "downsample.parquet",
        batch_idx: 0,
        columns: ["x:plant.x[0]"],
      }),
    }),
  );

  assertEquals(res.status, 200);
  const body = (await res.json()) as {
    total_rows: number;
    returned_rows: number;
  };

  assertEquals(body.total_rows, totalRows);
  // step = floor(6401 / 1600) = 4 → 约 1601 行；若默认值退回 2000 则会是 2135 行
  assert(body.returned_rows < totalRows);
  assert(body.returned_rows <= DEFAULT_MAX_POINTS + 2);
  assert(body.returned_rows >= DEFAULT_MAX_POINTS - 1);

  await close();
  await Deno.remove(tmpDir, { recursive: true });
});
