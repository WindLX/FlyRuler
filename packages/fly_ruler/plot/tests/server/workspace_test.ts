import {
  assert,
  assertEquals,
  assertExists,
  assertFalse,
  assertNotEquals,
} from "@std/assert";
import { createWorkspaceStore } from "../../server/workspace.ts";
import { getWorkspaceDir } from "../../server/cache.ts";
import { DEFAULT_MAX_POINTS } from "../../src/types/index.ts";
import { join } from "@std/path";

Deno.test("createWorkspaceStore saves workspace to cache dir, not rootDir", async () => {
  const tmpDir = await Deno.makeTempDir({ prefix: "fly-ruler-ws-test-" });
  const dataDir = join(tmpDir, "data");

  const store = await createWorkspaceStore(tmpDir, dataDir);

  // workspacePath should be in the cache dir, not in tmpDir/.runtime/
  assert(store.workspacePath.startsWith(getWorkspaceDir()));
  assertFalse(store.workspacePath.includes(".runtime"));

  await Deno.remove(tmpDir, { recursive: true });
});

Deno.test("load returns null when no workspace file exists", async () => {
  const tmpDir = await Deno.makeTempDir({ prefix: "fly-ruler-ws-test-" });
  const dataDir = join(tmpDir, "unique-data-dir");

  const store = await createWorkspaceStore(tmpDir, dataDir);
  const snapshot = await store.load();
  assertEquals(snapshot, null);

  await Deno.remove(tmpDir, { recursive: true });
});

Deno.test("save and load roundtrip preserves workspace data", async () => {
  const tmpDir = await Deno.makeTempDir({ prefix: "fly-ruler-ws-test-" });
  const dataDir = join(tmpDir, "data");

  const store = await createWorkspaceStore(tmpDir, dataDir);

  const snapshot = {
    theme: "dark" as const,
    leftPanelOpen: true,
    basketOpen: false,
    charts: [
      {
        id: "chart-1",
        title: "My Chart",
        x: 0,
        y: 0,
        w: 4,
        h: 3,
        curveStyles: [
          {
            curveKey: "src::batch::col",
            alias: "test curve",
            color: "#ff0000",
            linePattern: "solid" as const,
            lineWidth: 2,
            visible: true,
          },
        ],
      },
    ],
    selectedChartId: "chart-1",
    syncCharts: true,
    basketCurveKeys: ["src::batch::col"],
    queryWindow: { start: 0, end: 10 },
    maxPoints: 800,
  };

  const saved = await store.save(snapshot);
  assertEquals(saved.theme, "dark");
  assertEquals(saved.charts.length, 1);
  assertEquals(saved.charts[0].title, "My Chart");

  const loaded = await store.load();
  assertExists(loaded);
  assertEquals(loaded!.theme, "dark");
  assertEquals(loaded!.charts.length, 1);
  assertEquals(loaded!.charts[0].id, "chart-1");
  assertEquals(loaded!.charts[0].curveStyles[0].alias, "test curve");
  assertEquals(loaded!.syncCharts, true);
  assertEquals(loaded!.maxPoints, 800);
  assertEquals(loaded!.queryWindow, { start: 0, end: 10 });

  await Deno.remove(tmpDir, { recursive: true });
});

Deno.test("save overwrites existing workspace", async () => {
  const tmpDir = await Deno.makeTempDir({ prefix: "fly-ruler-ws-test-" });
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
  const tmpDir = await Deno.makeTempDir({ prefix: "fly-ruler-ws-test-" });
  const dataDir = join(tmpDir, "data");

  // Compute workspace ID the same way workspace.ts does
  const encoder = new TextEncoder();
  const data = encoder.encode(dataDir);
  const hashBuffer = await crypto.subtle.digest("SHA-1", data);
  const hashArray = Array.from(new Uint8Array(hashBuffer));
  const workspaceId = hashArray
    .map((b) => b.toString(16).padStart(2, "0"))
    .join("")
    .slice(0, 12);

  // Create old-style workspace file
  const oldWsDir = join(tmpDir, ".runtime", "workspaces");
  await Deno.mkdir(oldWsDir, { recursive: true });
  const oldPath = join(oldWsDir, `${workspaceId}.json`);
  const oldData = JSON.stringify({ theme: "dark", maxPoints: 400 }, null, 2) +
    "\n";
  await Deno.writeTextFile(oldPath, oldData);

  const store = await createWorkspaceStore(tmpDir, dataDir);
  const loaded = await store.load();
  assertExists(loaded);
  assertEquals(loaded!.theme, "dark");
  assertEquals(loaded!.maxPoints, 400);

  // Old file should be removed
  try {
    await Deno.stat(oldPath);
    assert(false, "old file should have been removed");
  } catch (error) {
    assertEquals((error as Record<string, unknown>).code, "ENOENT");
  }

  // New file should exist in cache dir
  assert(store.workspacePath.startsWith(getWorkspaceDir()));
  await Deno.stat(store.workspacePath); // throws if missing

  await Deno.remove(tmpDir, { recursive: true });
});

Deno.test("different dataDirs produce different workspace files", async () => {
  const tmpDir = await Deno.makeTempDir({ prefix: "fly-ruler-ws-test-" });

  const store1 = await createWorkspaceStore(tmpDir, join(tmpDir, "data1"));
  const store2 = await createWorkspaceStore(tmpDir, join(tmpDir, "data2"));

  assertNotEquals(store1.workspacePath, store2.workspacePath);

  await Deno.remove(tmpDir, { recursive: true });
});

Deno.test("workspace snapshot defaults maxPoints to the shared default", async () => {
  const tmpDir = await Deno.makeTempDir({ prefix: "fly-ruler-ws-test-" });
  const dataDir = join(tmpDir, "data");

  const store = await createWorkspaceStore(tmpDir, dataDir);
  const saved = await store.save({ theme: "dark" });

  // 与 server/data.ts 共用同一个降采样默认值，避免前后端不一致
  assertEquals(saved.maxPoints, DEFAULT_MAX_POINTS);
  assertEquals(DEFAULT_MAX_POINTS, 1600);

  const loaded = await store.load();
  assertExists(loaded);
  assertEquals(loaded!.maxPoints, DEFAULT_MAX_POINTS);

  await Deno.remove(tmpDir, { recursive: true });
});
