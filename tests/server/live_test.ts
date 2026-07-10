import { assertEquals, assertExists } from "@std/assert";
import { join } from "@std/path";
import { createPlotApplication } from "../../server/app.ts";

Deno.test("live websocket source appears in catalog and querySeries", async () => {
  const tmpDir = await Deno.makeTempDir({ prefix: "fly-ruler-live-test-" });
  const dataDir = join(tmpDir, "data");
  await Deno.mkdir(dataDir);
  const { app, close } = await createPlotApplication({
    dataDir,
    rootDir: tmpDir,
    host: "127.0.0.1",
    port: 0,
  });

  const cleanup: Array<() => Promise<void>> = [];
  let listenInfo: { port: number } | null = null;
  const listening = new Promise<void>((resolve) => {
    const server = Deno.serve(
      {
        hostname: "127.0.0.1",
        port: 0,
        onListen(info) {
          listenInfo = info;
          resolve();
        },
      },
      app.fetch,
    );
    cleanup.push(async () => {
      await server.shutdown();
    });
  });

  try {
    await listening;
    assertExists(listenInfo);
    const info = listenInfo as { port: number };
    const base = `127.0.0.1:${info.port}`;
    const socket = new WebSocket(`ws://${base}/api/live/ws`);
    await new Promise<void>((resolve, reject) => {
      socket.onopen = () => resolve();
      socket.onerror = () => reject(new Error("websocket failed to open"));
    });
    socket.send(
      JSON.stringify({
        type: "schema",
        source_id: "live_test",
        columns: ["batch", "step", "time", "y:value"],
        metadata: { backend: "live-test" },
      }),
    );
    socket.send(
      JSON.stringify({
        type: "append",
        source_id: "live_test",
        rows: [
          { batch: 0, step: 0, time: 0.0, "y:value": 1.0 },
          { batch: 0, step: 1, time: 0.1, "y:value": 2.0 },
        ],
      }),
    );
    await new Promise((resolve) => setTimeout(resolve, 50));

    const catalog =
      (await (await fetch(`http://${base}/api/catalog`)).json()) as Array<{
        id: string;
        metadata?: { live?: boolean };
      }>;
    const liveEntry = catalog.find((entry) => entry.id === "live_test");
    assertExists(liveEntry);
    assertEquals(liveEntry.metadata?.live, true);

    const structure =
      (await (await fetch(`http://${base}/api/catalog/live_test`)).json()) as {
        columns: string[];
        time_range: { min: number; max: number };
      };
    assertEquals(structure.columns, ["batch", "step", "time", "y:value"]);
    assertEquals(structure.time_range.max, 0.1);

    const series = (await (
      await fetch(`http://${base}/api/series/query`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          selections: [{ sourceId: "live_test", batch: 0, column: "y:value" }],
        }),
      })
    ).json()) as { series: Array<{ points: Array<[number, number]> }> };
    assertEquals(series.series[0]?.points, [
      [0.0, 1.0],
      [0.1, 2.0],
    ]);
    socket.close();
  } finally {
    for (const cleanupFn of cleanup) {
      await cleanupFn();
    }
    await close();
    await Deno.remove(tmpDir, { recursive: true });
  }
});
