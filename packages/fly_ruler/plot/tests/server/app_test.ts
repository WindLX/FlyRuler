import { assertEquals, assertExists, assertStringIncludes } from "@std/assert";
import { createPlotApplication } from "../../server/app.ts";
import { clearCache, getCacheDir } from "../../server/cache.ts";
import { join } from "@std/path";

Deno.test("DELETE /api/cache returns success with path and removed count", async () => {
  const tmpDir = await Deno.makeTempDir({ prefix: "fly-ruler-app-test-" });
  const dataDir = join(tmpDir, "data");
  await Deno.mkdir(dataDir);

  const { app, close } = await createPlotApplication({
    dataDir,
    rootDir: tmpDir,
    host: "127.0.0.1",
    port: 0,
  });

  // Pre-populate cache with a file so we can verify it clears
  const cacheDir = getCacheDir();
  await Deno.mkdir(join(cacheDir, "workspaces"), { recursive: true });
  await Deno.writeTextFile(join(cacheDir, "workspaces", "test.json"), "{}");

  const req = new Request("http://localhost/api/cache", { method: "DELETE" });
  const res = await app.fetch(req);

  assertEquals(res.status, 200);
  const body = await res.json();
  assertEquals(body.status, "ok");
  assertStringIncludes(body.message, "Cache cleared");
  assertEquals(body.path, cacheDir);
  assertExists(body.removed);
  assertEquals(typeof body.removed, "number");

  await close();
  await Deno.remove(tmpDir, { recursive: true });
});

Deno.test("DELETE /api/cache works on empty cache", async () => {
  const tmpDir = await Deno.makeTempDir({ prefix: "fly-ruler-app-test-" });
  const dataDir = join(tmpDir, "data");
  await Deno.mkdir(dataDir);

  // Clear cache first so it's empty
  await clearCache();

  const { app, close } = await createPlotApplication({
    dataDir,
    rootDir: tmpDir,
    host: "127.0.0.1",
    port: 0,
  });

  const req = new Request("http://localhost/api/cache", { method: "DELETE" });
  const res = await app.fetch(req);

  assertEquals(res.status, 200);
  const body = await res.json();
  assertEquals(body.status, "ok");
  assertEquals(body.removed, 0);

  await close();
  await Deno.remove(tmpDir, { recursive: true });
});

Deno.test("GET /api/health returns ok with data_dir", async () => {
  const tmpDir = await Deno.makeTempDir({ prefix: "fly-ruler-app-test-" });
  const dataDir = join(tmpDir, "data");
  await Deno.mkdir(dataDir);

  const {
    app,
    dataDir: _appDataDir,
    close,
  } = await createPlotApplication({
    dataDir,
    rootDir: tmpDir,
    host: "127.0.0.1",
    port: 0,
  });

  const req = new Request("http://localhost/api/health");
  const res = await app.fetch(req);

  assertEquals(res.status, 200);
  const body = await res.json();
  assertEquals(body.status, "ok");
  assertStringIncludes(body.data_dir, "data");

  await close();
  await Deno.remove(tmpDir, { recursive: true });
});

// ── Upstream-compat tests (new compiled_model metadata, effect category) ──

const TEST_DATA_DIR = join(import.meta.dirname!, "test-data");

Deno.test("GET /api/catalog returns metadata with compiled_model fields", async () => {
  const { app, close } = await createPlotApplication({
    dataDir: TEST_DATA_DIR,
    rootDir: TEST_DATA_DIR,
    host: "127.0.0.1",
    port: 0,
  });

  const req = new Request("http://localhost/api/catalog");
  const res = await app.fetch(req);

  assertEquals(res.status, 200);
  const body = (await res.json()) as Array<Record<string, unknown>>;
  assertExists(body.length > 0);
  const entry = body[0]!;
  assertExists(entry.metadata);
  const meta = entry.metadata as Record<string, unknown>;

  // Top-level backend / dt should be lifted from compiled_model
  assertEquals(meta.backend, "NumPyBackend");
  assertEquals(meta.dt, 0.01);

  // New fields lifted from compiled_model
  assertEquals(meta.n_x, 2);
  assertEquals(meta.n_u, 1);
  assertEquals(meta.n_y, 2);
  assertExists(Array.isArray(meta.execution_order));
  assertEquals((meta.execution_order as string[])[0], "Root.ss");

  await close();
});

Deno.test("GET /api/catalog/:id structure includes effect category in variable tree", async () => {
  const { app, close } = await createPlotApplication({
    dataDir: TEST_DATA_DIR,
    rootDir: TEST_DATA_DIR,
    host: "127.0.0.1",
    port: 0,
  });

  const req = new Request("http://localhost/api/catalog/test_data");
  const res = await app.fetch(req);
  assertEquals(res.status, 200);
  const body = (await res.json()) as { variables: Record<string, unknown> };

  // Should have effect category
  assertExists(body.variables.effect);
  const effectGroup = body.variables.effect as Record<string, unknown>;
  assertExists(effectGroup["Root.ss::energy"]);

  // Should have p (parameters) category with array entries
  assertExists(body.variables.p);
  const paramGroup = body.variables.p as Record<string, unknown>;
  assertExists(paramGroup["Root.ss::A"]);
  assertExists(Array.isArray(paramGroup["Root.ss::A"]));
  assertEquals((paramGroup["Root.ss::A"] as Array<unknown>).length, 2);

  await close();
});

Deno.test("POST /api/series/query returns data for effect and parameter columns", async () => {
  const { app, close } = await createPlotApplication({
    dataDir: TEST_DATA_DIR,
    rootDir: TEST_DATA_DIR,
    host: "127.0.0.1",
    port: 0,
  });

  const req = new Request("http://localhost/api/series/query", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      selections: [
        { sourceId: "test_data", batch: 0, column: "effect:Root.ss::energy" },
        { sourceId: "test_data", batch: 0, column: "p:Root.ss::A[0]" },
      ],
    }),
  });
  const res = await app.fetch(req);
  assertEquals(res.status, 200);
  const body = (await res.json()) as { series: Array<Record<string, unknown>> };
  assertEquals(body.series.length, 2);

  const effectSeries = body.series.find((s) =>
    s.column === "effect:Root.ss::energy"
  );
  assertExists(effectSeries);
  assertExists((effectSeries!.points as Array<unknown>).length > 0);

  const paramSeries = body.series.find((s) => s.column === "p:Root.ss::A[0]");
  assertExists(paramSeries);
  assertExists((paramSeries!.points as Array<unknown>).length > 0);

  await close();
});

// ── dev mode semantics: static assets are not cached, errors carry stacks ──

async function createAppWithDist(
  distDir: string,
  dataDir: string,
  dev: boolean,
) {
  await Deno.mkdir(distDir, { recursive: true });
  await Deno.writeTextFile(join(distDir, "index.html"), "<!doctype html>");
  return await createPlotApplication({
    dataDir,
    rootDir: distDir,
    host: "127.0.0.1",
    port: 0,
    dev,
    distDir,
  });
}

Deno.test("dev mode serves static assets with no-store cache control", async () => {
  const tmpDir = await Deno.makeTempDir({ prefix: "fly-ruler-app-test-" });
  const dataDir = join(tmpDir, "data");
  const distDir = join(tmpDir, "dist");
  await Deno.mkdir(dataDir);

  const { app, close } = await createAppWithDist(distDir, dataDir, true);

  const res = await app.fetch(new Request("http://localhost/index.html"));
  assertEquals(res.status, 200);
  assertEquals(res.headers.get("cache-control"), "no-store");

  await close();
  await Deno.remove(tmpDir, { recursive: true });
});

Deno.test("production mode does not force no-store on static assets", async () => {
  const tmpDir = await Deno.makeTempDir({ prefix: "fly-ruler-app-test-" });
  const dataDir = join(tmpDir, "data");
  const distDir = join(tmpDir, "dist");
  await Deno.mkdir(dataDir);

  const { app, close } = await createAppWithDist(distDir, dataDir, false);

  const res = await app.fetch(new Request("http://localhost/index.html"));
  assertEquals(res.status, 200);
  assertEquals(res.headers.get("cache-control"), null);

  await close();
  await Deno.remove(tmpDir, { recursive: true });
});

Deno.test("dev mode includes a stack in API error responses", async () => {
  const tmpDir = await Deno.makeTempDir({ prefix: "fly-ruler-app-test-" });
  const dataDir = join(tmpDir, "data");
  await Deno.mkdir(dataDir);

  const { app, close } = await createPlotApplication({
    dataDir,
    rootDir: tmpDir,
    host: "127.0.0.1",
    port: 0,
    dev: true,
  });

  const res = await app.fetch(
    new Request("http://localhost/api/catalog/definitely-missing"),
  );
  assertEquals(res.status, 404);
  const body = (await res.json()) as { detail: string; stack?: string };
  assertStringIncludes(body.detail, "not found");
  assertExists(body.stack);

  await close();
  await Deno.remove(tmpDir, { recursive: true });
});

Deno.test("production mode omits the stack from API error responses", async () => {
  const tmpDir = await Deno.makeTempDir({ prefix: "fly-ruler-app-test-" });
  const dataDir = join(tmpDir, "data");
  await Deno.mkdir(dataDir);

  const { app, close } = await createPlotApplication({
    dataDir,
    rootDir: tmpDir,
    host: "127.0.0.1",
    port: 0,
  });

  const res = await app.fetch(
    new Request("http://localhost/api/catalog/definitely-missing"),
  );
  assertEquals(res.status, 404);
  const body = (await res.json()) as { detail: string; stack?: string };
  assertEquals(body.stack, undefined);

  await close();
  await Deno.remove(tmpDir, { recursive: true });
});
