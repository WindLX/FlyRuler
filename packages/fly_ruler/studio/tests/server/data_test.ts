import { assert, assertEquals } from "@std/assert";
import { join } from "@std/path";
import { DuckDBConnection } from "@duckdb/node-api";
import { createStudioApplication } from "../../server/app.ts";
import { DEFAULT_MAX_POINTS } from "../../src/types/index.ts";

Deno.test("series query preserves default downsampling with explicitly registered sources", async () => {
  const tmp = await Deno.makeTempDir();
  const dataDir = join(tmp, "results");
  await Deno.mkdir(dataDir);
  const totalRows = DEFAULT_MAX_POINTS * 4 + 1;
  const parquetPath = join(dataDir, "downsample.parquet");
  const connection = await DuckDBConnection.create();
  await connection.run(
    `copy (select 0 as batch,i as step,i*0.01 as time,i*1.0 as "x:plant::x[0]" from range(${totalRows}) t(i)) to '${parquetPath}' (format parquet)`,
  );
  connection.closeSync();
  const { app, close } = await createStudioApplication({
    rootDir: tmp,
    host: "127.0.0.1",
    port: 0,
    cacheDir: join(tmp, "cache"),
    initialPaths: [dataDir],
  });
  const resources =
    (await (await app.fetch(new Request("http://local/api/resources"))).json())
      .resources;
  const sourceId = resources[0].id;
  const response = await app.fetch(
    new Request("http://local/api/series/query", {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({
        selections: [{ sourceId, batch: 0, column: "x:plant::x[0]" }],
      }),
    }),
  );
  assertEquals(response.status, 200);
  const body = await response.json();
  const structure = await (await app.fetch(
    new Request(`http://local/api/catalog/structure?sourceId=${sourceId}`),
  )).json();
  assert(
    body.series[0].points.length >= DEFAULT_MAX_POINTS - 1,
    JSON.stringify({ body, structure }),
  );
  assert(body.series[0].points.length <= DEFAULT_MAX_POINTS + 2);
  await close();
  await Deno.remove(tmp, { recursive: true });
});
