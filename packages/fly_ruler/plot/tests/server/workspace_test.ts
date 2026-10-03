import { assertEquals, assertNotEquals, assertRejects } from "@std/assert";
import { join } from "@std/path";
import { createWorkspaceStore } from "../../server/workspace.ts";
import { sampleView } from "./fixtures.ts";

Deno.test("new PlotView roundtrip and legacy file preservation", async () => {
  const temp = await Deno.makeTempDir();
  const store = await createWorkspaceStore(temp, join(temp, "data"));
  const oldPath = store.workspacePath.replace(".view-v1.json", ".json");
  try {
    assertEquals(await store.load(), { view: null, warnings: [] });
    await Deno.mkdir(join(oldPath, ".."), { recursive: true });
    await Deno.writeTextFile(oldPath, '{"charts":[]}');
    const old = await store.load();
    assertEquals(old.view, null);
    assertEquals(old.warnings.length, 1);
    await store.save(sampleView());
    const loaded = await store.load();
    assertEquals(loaded.view?.runs, sampleView().runs);
    assertEquals(
      loaded.view?.charts[0].viewState,
      sampleView().charts[0].viewState,
    );
    assertEquals(await Deno.readTextFile(oldPath), '{"charts":[]}');
    assertNotEquals(
      store.workspacePath,
      (await createWorkspaceStore(temp, join(temp, "other"))).workspacePath,
    );
    await assertRejects(() => store.save({ version: 0 }));
  } finally {
    await Deno.remove(oldPath);
    await Deno.remove(store.workspacePath);
    await Deno.remove(temp, { recursive: true });
  }
});
