import { assertEquals, assertExists, assertStringIncludes } from "@std/assert";
import { createGraphApplication } from "../../server/app.ts";
import { clearCache, getCacheDir } from "../../server/cache.ts";
import { join } from "@std/path";

Deno.test("GET /api/health returns ok with data_dir", async () => {
  const tmpDir = await Deno.makeTempDir({ prefix: "fr-graph-app-test-" });

  const { app, dataDir, close } = await createGraphApplication({
    dataDir: tmpDir,
    rootDir: tmpDir,
    host: "127.0.0.1",
    port: 0,
  });

  const req = new Request("http://localhost/api/health");
  const res = await app.fetch(req);

  assertEquals(res.status, 200);
  const body = await res.json();
  assertEquals(body.status, "ok");
  assertStringIncludes(body.data_dir, tmpDir);

  await close();
  await Deno.remove(tmpDir, { recursive: true });
});

Deno.test("GET /api/system returns null when no JSON file exists", async () => {
  const tmpDir = await Deno.makeTempDir({ prefix: "fr-graph-app-test-" });

  const { app, close } = await createGraphApplication({
    dataDir: tmpDir,
    rootDir: tmpDir,
    host: "127.0.0.1",
    port: 0,
  });

  const req = new Request("http://localhost/api/system");
  const res = await app.fetch(req);

  assertEquals(res.status, 200);
  const body = await res.json();
  assertEquals(body, null);

  await close();
  await Deno.remove(tmpDir, { recursive: true });
});

Deno.test("DELETE /api/cache returns success with path and removed count", async () => {
  const tmpDir = await Deno.makeTempDir({ prefix: "fr-graph-app-test-" });

  const { app, close } = await createGraphApplication({
    dataDir: tmpDir,
    rootDir: tmpDir,
    host: "127.0.0.1",
    port: 0,
  });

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

  await close();
  await Deno.remove(tmpDir, { recursive: true });
});

Deno.test("GET/PUT /api/workspace roundtrip", async () => {
  const tmpDir = await Deno.makeTempDir({ prefix: "fr-graph-app-test-" });

  const { app, close } = await createGraphApplication({
    dataDir: tmpDir,
    rootDir: tmpDir,
    host: "127.0.0.1",
    port: 0,
  });

  // Load should return null initially
  const getReq = new Request("http://localhost/api/workspace");
  const getRes = await app.fetch(getReq);
  assertEquals(getRes.status, 200);
  assertEquals(await getRes.json(), null);

  // Save a workspace
  const snapshot = { theme: "dark", leftPanelOpen: false, rightPanelOpen: true };
  const putReq = new Request("http://localhost/api/workspace", {
    method: "PUT",
    body: JSON.stringify(snapshot),
  });
  const putRes = await app.fetch(putReq);
  assertEquals(putRes.status, 200);
  const putBody = await putRes.json();
  assertEquals(putBody.status, "ok");

  // Load should return the saved snapshot
  const getReq2 = new Request("http://localhost/api/workspace");
  const getRes2 = await app.fetch(getReq2);
  assertEquals(getRes2.status, 200);
  const loadedBody = await getRes2.json();
  assertExists(loadedBody);
  assertEquals(loadedBody.theme, "dark");
  assertEquals(loadedBody.leftPanelOpen, false);
  assertEquals(loadedBody.rightPanelOpen, true);

  await close();
  await Deno.remove(tmpDir, { recursive: true });
});
