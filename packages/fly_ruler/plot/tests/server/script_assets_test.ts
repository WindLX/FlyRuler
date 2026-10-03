import { assertEquals, assertRejects } from "@std/assert";
import { join } from "@std/path";
import {
  initializeScriptWorkspace,
  readScriptExample,
  readScriptTypes,
} from "../../server/script_assets.ts";
Deno.test("offline script workspace matches downloads and never overwrites existing files", async () => {
  const temp = await Deno.makeTempDir();
  try {
    const directory = join(temp, "analysis");
    await initializeScriptWorkspace(directory);
    assertEquals(
      await Deno.readTextFile(join(directory, "plot-api.ts")),
      await readScriptTypes(),
    );
    assertEquals(
      await Deno.readTextFile(join(directory, "comparison.ts")),
      await readScriptExample(),
    );
    assertEquals(
      (await Deno.readTextFile(join(directory, "comparison.ts"))).includes(
        "'./plot-api.ts'",
      ),
      true,
    );
    assertEquals(
      JSON.parse(await Deno.readTextFile(join(directory, "deno.json"))).tasks
        .check,
      "deno check --no-config --no-lock --no-remote --no-npm comparison.ts",
    );
    await Deno.writeTextFile(join(directory, "comparison.ts"), "user script");
    await assertRejects(
      () => initializeScriptWorkspace(directory),
      Error,
      "already exists",
    );
    assertEquals(
      await Deno.readTextFile(join(directory, "comparison.ts")),
      "user script",
    );
    const existing = join(temp, "existing");
    await Deno.mkdir(existing);
    await Deno.writeTextFile(join(existing, "deno.json"), "user config");
    await assertRejects(() => initializeScriptWorkspace(existing));
    await assertRejects(
      () => Deno.stat(join(existing, "plot-api.ts")),
      Deno.errors.NotFound,
    );
  } finally {
    await Deno.remove(temp, { recursive: true });
  }
});
