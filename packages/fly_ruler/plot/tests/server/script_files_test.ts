import { assertEquals, assertRejects } from "@std/assert";
import { join } from "@std/path";
import { createScriptFiles } from "../../server/script_files.ts";

Deno.test("script workspace saves with revisions, rejects unknown files and preserves conflicts", async () => {
  const dir = await Deno.makeTempDir();
  await Deno.writeTextFile(join(dir, "main.ts"), "export default () => ({})");
  await Deno.writeTextFile(join(dir, "helper.ts"), "export const value = 1");
  await Deno.writeTextFile(
    join(dir, "plot-api.ts"),
    "export type PlotScript = unknown",
  );
  const files = await createScriptFiles(join(dir, "main.ts"));
  try {
    assertEquals((await files.list()).files, [
      "helper.ts",
      "main.ts",
      "plot-api.ts",
    ]);
    const file = await files.read("main.ts");
    await files.save(file.id, "// changed", file.revision);
    assertEquals(await Deno.readTextFile(join(dir, file.id)), "// changed");
    await assertRejects(
      () => files.save(file.id, "// stale", file.revision),
      Error,
      "changed on disk",
    );
    assertEquals(await Deno.readTextFile(join(dir, file.id)), "// changed");
    await assertRejects(() => files.read("../main.ts"), Error, "Unknown");
    const api = await files.read("plot-api.ts");
    await assertRejects(
      () => files.save(api.id, "overwrite", api.revision),
      Error,
      "read-only",
    );
    const helper = await files.read("helper.ts");
    const outcomes = await Promise.allSettled([
      files.save(helper.id, "// one", helper.revision),
      files.save(helper.id, "// two", helper.revision),
    ]);
    assertEquals(outcomes.map((x) => x.status), ["fulfilled", "rejected"]);
  } finally {
    await files.close();
    await Deno.remove(dir, { recursive: true });
  }
});

Deno.test("script watcher observes adjacent modules and does not execute them", async () => {
  const dir = await Deno.makeTempDir();
  await Deno.writeTextFile(
    join(dir, "main.ts"),
    "invalid script, should not execute",
  );
  await Deno.writeTextFile(join(dir, "helper.ts"), "export const x = 1");
  const files = await createScriptFiles(join(dir, "main.ts"));
  let resolveChanged!: () => void;
  const changed = new Promise<void>((resolve) => {
    resolveChanged = resolve;
  });
  const timeout = setTimeout(() => resolveChanged(), 3000);
  let notifications = 0;
  files.watch(() => {
    notifications++;
    resolveChanged();
  });
  try {
    await Deno.writeTextFile(join(dir, "helper.ts"), "export const x = 2");
    await changed;
    assertEquals(notifications > 0, true);
  } finally {
    clearTimeout(timeout);
    await files.close();
    await Deno.remove(dir, { recursive: true });
  }
});
