import {
  assertEquals,
  assertNotEquals,
  assertRejects,
  assertThrows,
} from "@std/assert";
import { join } from "@std/path";
import { createDataAccess } from "../../server/data.ts";
import { collectContext, resolveView } from "../../server/view.ts";
import { sampleView } from "./fixtures.ts";
import { parsePlotView } from "../../src/types/view.ts";
import { executeScript } from "../../server/script.ts";
import { changedSources } from "../../server/watch.ts";
import { exportPython } from "../../server/export.ts";

const fixture = new URL("./test-data/test_data.parquet", import.meta.url);
Deno.test("nested duplicate names, batches, safe paths and missing selection modes", async () => {
  const temp = await Deno.makeTempDir();
  await Deno.mkdir(join(temp, "a"));
  await Deno.mkdir(join(temp, "b"));
  await Deno.copyFile(fixture, join(temp, "a", "run.parquet"));
  await Deno.copyFile(fixture, join(temp, "b", "run.parquet"));
  const data = await createDataAccess(temp);
  try {
    const context = await collectContext(data);
    assertEquals(context.sources.map((source) => source.id), [
      "a/run.parquet",
      "b/run.parquet",
    ]);
    assertEquals(context.sources[0].structure.batches, [0, 1]);
    assertEquals(context.sources[0].structure.batchStarts["0"], 0);
    const view = sampleView("a/run.parquet");
    assertEquals(resolveView(view, context).warnings, []);
    view.charts[0].curveStyles[0].curveKey = JSON.stringify([
      "a/run.parquet",
      0,
      "y:missing",
    ]);
    assertEquals(
      resolveView(view, context).view.charts[0].curveStyles.length,
      0,
    );
    assertEquals(resolveView(view, context).warnings.length, 1);
    assertThrows(() => resolveView({ ...view, missing: "strict" }, context));
    assertThrows(() =>
      parsePlotView({ ...view, charts: [...view.charts, ...view.charts] })
    );
    await assertRejects(() => data.getStructure("../a/run.parquet"));
    assertEquals(
      changedSources(temp, [
        join(temp, "a/run_metadata.json"),
        join(temp, "a/run.parquet"),
      ]),
      ["a/run.parquet"],
    );
    const response = await data.querySeries({
      selections: [{
        sourceId: "b/run.parquet",
        batch: 1,
        column: "y:position",
      }],
    });
    assertEquals(response.series[0].sourceId, "b/run.parquet");
  } finally {
    await data.close();
    await Deno.remove(temp, { recursive: true });
  }
});

Deno.test("fresh TS graph, type failures and Python export without executing Python", async () => {
  const temp = await Deno.makeTempDir();
  const data = await createDataAccess(
    new URL("./test-data/", import.meta.url).pathname,
  );
  try {
    const context = await collectContext(data);
    const helper = join(temp, "helper.ts");
    const script = join(temp, "view.ts");
    await Deno.writeTextFile(helper, `export const name = 'first';`);
    await Deno.writeTextFile(
      script,
      `import { name } from './helper.ts';\nexport default () => ({ ...${
        JSON.stringify(sampleView())
      }, runs: [{ ...${JSON.stringify(sampleView().runs[0])}, name }] });`,
    );
    assertEquals(
      parsePlotView((await executeScript(script, context)).result?.view)
        .runs[0].name,
      "first",
    );
    await Deno.writeTextFile(helper, `export const name = 'second';`);
    assertEquals(
      parsePlotView((await executeScript(script, context)).result?.view)
        .runs[0].name,
      "second",
    );
    // 类型检查失败属于脚本自身问题：不回落到异常，而是返回带 stderr 的结果。
    await Deno.writeTextFile(
      script,
      'const value: number = "bad"; export default () => value;',
    );
    const typeFailure = await executeScript(script, context);
    assertEquals(typeFailure.result, undefined);
    assertNotEquals(typeFailure.exitCode, 0);
    assertEquals(
      typeFailure.stderr?.includes("Type 'string' is not assignable") ?? false,
      true,
    );

    // 运行时抛错同样以 stdout/stderr 形式返回，而不是抛异常。
    await Deno.writeTextFile(
      script,
      'export default () => { throw new Error("failed intentionally") };',
    );
    const runtimeFailure = await executeScript(script, context);
    assertEquals(runtimeFailure.result, undefined);
    assertEquals(runtimeFailure.exitCode, 1);
    assertEquals(
      runtimeFailure.stderr?.includes("failed intentionally") ?? false,
      true,
    );
    const result = await exportPython(
      sampleView(),
      context,
      join(temp, "export"),
      true,
    );
    assertEquals(result.sources, ["test_data.parquet"]);
    assertEquals(
      (await Deno.stat(join(temp, "export/data/test_data.parquet"))).size,
      (await Deno.stat(fixture)).size,
    );
    const python = await Deno.readTextFile(join(temp, "export/plot.py"));
    assertEquals(python.includes("pq.read_table"), true);
    assertEquals(
      JSON.parse(await Deno.readTextFile(join(temp, "export/view.json")))
        .dataRoot,
      "data",
    );
  } finally {
    await data.close();
    await Deno.remove(temp, { recursive: true });
  }
});

Deno.test("recursive watcher reports metadata-only changes", async () => {
  const { watchCatalog } = await import("../../server/watch.ts");
  const root = await Deno.makeTempDir();
  await Deno.mkdir(join(root, "nested"));
  let finish!: (sources: string[]) => void;
  const event = new Promise<string[]>((resolve) => {
    finish = resolve;
  });
  const watcher = watchCatalog(root, (payload) => finish(payload.sources));
  let timeout: ReturnType<typeof setTimeout> | undefined;
  try {
    await Deno.writeTextFile(join(root, "nested/run_metadata.json"), "{}");
    const sources = await Promise.race([
      event,
      new Promise<never>((_, reject) => {
        timeout = setTimeout(
          () => reject(new Error("No recursive metadata event")),
          3000,
        );
      }),
    ]);
    assertEquals(sources, ["nested/run.parquet"]);
  } finally {
    clearTimeout(timeout);
    await watcher.close();
    await Deno.remove(root, { recursive: true });
  }
});
