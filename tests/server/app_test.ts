import { assertEquals, assertExists, assertStringIncludes } from "@std/assert";
import { createGraphApplication } from "../../server/app.ts";
import { join } from "@std/path";

Deno.test("GET /api/health returns ok with file path", async () => {
  const repoRoot = join(import.meta.dirname!, "..", "..");
  const filePath = join(repoRoot, "test_data", "test_system.json");

  const { app, filePath: appFilePath, close } = await createGraphApplication({
    filePath,
    rootDir: repoRoot,
    host: "127.0.0.1",
    port: 0,
  });

  const req = new Request("http://localhost/api/health");
  const res = await app.fetch(req);

  assertEquals(res.status, 200);
  const body = await res.json();
  assertEquals(body.status, "ok");
  assertStringIncludes(body.file, "test_system.json");

  await close();
});

Deno.test("GET /api/system returns SystemData", async () => {
  const repoRoot = join(import.meta.dirname!, "..", "..");
  const filePath = join(repoRoot, "test_data", "test_system.json");

  const { app, close } = await createGraphApplication({
    filePath,
    rootDir: repoRoot,
    host: "127.0.0.1",
    port: 0,
  });

  const req = new Request("http://localhost/api/system");
  const res = await app.fetch(req);

  assertEquals(res.status, 200);
  const body = await res.json();
  assertExists(body);
  assertEquals(typeof body.name, "string");
  assertExists(body.blocks);

  await close();
});
