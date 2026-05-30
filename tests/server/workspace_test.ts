import { assertEquals, assertExists, assertFalse, assertNotEquals, assert } from "@std/assert";
import { createWorkspaceStore } from "../../server/workspace.ts";
import { getWorkspaceDir } from "../../server/cache.ts";
import { join } from "@std/path";

Deno.test("createWorkspaceStore saves workspace to cache dir, not rootDir", async () => {
  const tmpDir = await Deno.makeTempDir({ prefix: "fr-graph-ws-test-" });
  const dataDir = join(tmpDir, "data");

  const store = await createWorkspaceStore(tmpDir, dataDir);

  assert(store.workspacePath.startsWith(getWorkspaceDir()));
  assertFalse(store.workspacePath.includes(".runtime"));

  await Deno.remove(tmpDir, { recursive: true });
});

Deno.test("load returns null when no workspace file exists", async () => {
  const tmpDir = await Deno.makeTempDir({ prefix: "fr-graph-ws-test-" });
  const dataDir = join(tmpDir, "unique-data-dir");

  const store = await createWorkspaceStore(tmpDir, dataDir);
  const snapshot = await store.load();
  assertEquals(snapshot, null);

  await Deno.remove(tmpDir, { recursive: true });
});

Deno.test("save and load roundtrip preserves workspace data", async () => {
  const tmpDir = await Deno.makeTempDir({ prefix: "fr-graph-ws-test-" });
  const dataDir = join(tmpDir, "data");

  const store = await createWorkspaceStore(tmpDir, dataDir);

  const snapshot = {
    theme: "dark" as const,
    leftPanelOpen: false,
    rightPanelOpen: true,
  };

  const saved = await store.save(snapshot);
  assertEquals(saved.theme, "dark");
  assertEquals(saved.leftPanelOpen, false);

  const loaded = await store.load();
  assertExists(loaded);
  assertEquals(loaded!.theme, "dark");
  assertEquals(loaded!.leftPanelOpen, false);
  assertEquals(loaded!.rightPanelOpen, true);

  await Deno.remove(tmpDir, { recursive: true });
});

Deno.test("save overwrites existing workspace", async () => {
  const tmpDir = await Deno.makeTempDir({ prefix: "fr-graph-ws-test-" });
  const dataDir = join(tmpDir, "data");

  const store = await createWorkspaceStore(tmpDir, dataDir);

  await store.save({ theme: "dark" });
  await store.save({ theme: "light" });

  const loaded = await store.load();
  assertExists(loaded);
  assertEquals(loaded!.theme, "light");

  await Deno.remove(tmpDir, { recursive: true });
});

Deno.test("migrates workspace from old .runtime/ location", async () => {
  const tmpDir = await Deno.makeTempDir({ prefix: "fr-graph-ws-test-" });
  const dataDir = join(tmpDir, "data");

  const encoder = new TextEncoder();
  const data = encoder.encode(dataDir);
  const hashBuffer = await crypto.subtle.digest("SHA-1", data);
  const hashArray = Array.from(new Uint8Array(hashBuffer));
  const workspaceId = hashArray
    .map((b) => b.toString(16).padStart(2, "0"))
    .join("")
    .slice(0, 12);

  const oldWsDir = join(tmpDir, ".runtime", "workspaces");
  await Deno.mkdir(oldWsDir, { recursive: true });
  const oldPath = join(oldWsDir, `${workspaceId}.json`);
  const oldData = JSON.stringify({ theme: "dark" }, null, 2) + "\n";
  await Deno.writeTextFile(oldPath, oldData);

  const store = await createWorkspaceStore(tmpDir, dataDir);
  const loaded = await store.load();
  assertExists(loaded);
  assertEquals(loaded!.theme, "dark");

  try {
    await Deno.stat(oldPath);
    assert(false, "old file should have been removed");
  } catch (error) {
    assertEquals((error as Record<string, unknown>).code, "ENOENT");
  }

  assert(store.workspacePath.startsWith(getWorkspaceDir()));
  await Deno.stat(store.workspacePath);

  await Deno.remove(tmpDir, { recursive: true });
});

Deno.test("different dataDirs produce different workspace files", async () => {
  const tmpDir = await Deno.makeTempDir({ prefix: "fr-graph-ws-test-" });

  const store1 = await createWorkspaceStore(tmpDir, join(tmpDir, "data1"));
  const store2 = await createWorkspaceStore(tmpDir, join(tmpDir, "data2"));

  assertNotEquals(store1.workspacePath, store2.workspacePath);

  await Deno.remove(tmpDir, { recursive: true });
});
