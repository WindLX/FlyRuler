import { assert, assertEquals } from "@std/assert";
import { join } from "@std/path";
import { changedSources, watchCatalog } from "../../server/watch.ts";

/** 数据目录监听的行为：合并事件、容忍目录缺失。 */

Deno.test("changedSources maps parquet and metadata events to source names", () => {
  assertEquals(
    changedSources("/data", [
      "/data/a.parquet",
      "/data/b_metadata.json",
      "/data/ignored.txt",
      "/data/a.parquet",
    ]),
    ["a.parquet", "b.parquet"],
  );
});

Deno.test("watchCatalog tolerates a data directory that does not exist yet", async () => {
  const root = await Deno.makeTempDir();
  const missing = join(root, "results");
  const events: string[][] = [];

  // 目录不存在时不应抛错，服务可以先于数据目录启动。
  const watcher = watchCatalog(missing, (event) => {
    events.push(event.sources);
  });
  await Deno.mkdir(missing, { recursive: true });
  // 目录出现后监听才建立，因此先要求一次整目录重扫，再由后续写入驱动事件。
  await waitFor(() => events.length > 0);
  await Deno.writeTextFile(join(missing, "late.parquet"), "data");
  await waitFor(() => events.some((batch) => batch.includes("late.parquet")));
  await watcher.close();

  await Deno.remove(root, { recursive: true });
});

Deno.test("watchCatalog reports new parquet files by relative name", async () => {
  const root = await Deno.makeTempDir();
  const events: string[][] = [];
  const watcher = watchCatalog(root, (event) => {
    events.push(event.sources);
  });

  await Deno.writeTextFile(join(root, "first.parquet"), "data");
  await waitFor(() => events.some((batch) => batch.includes("first.parquet")));
  await watcher.close();

  assert(events.length > 0);
  await Deno.remove(root, { recursive: true });
});

/** 轮询等待条件成立，超时则抛错，避免依赖固定睡眠时间。 */
async function waitFor(condition: () => boolean, timeoutMs = 8000) {
  const deadline = Date.now() + timeoutMs;
  while (Date.now() < deadline) {
    if (condition()) return;
    await new Promise((resolve) => setTimeout(resolve, 50));
  }
  throw new Error("timed out waiting for catalog change event");
}
