import { assertEquals, assertExists, assertStringIncludes } from "@std/assert";
import { join } from "@std/path";
import { createGraphApplication } from "../../server/app.ts";

Deno.test("GET /api/health returns artifact metadata", async () => {
  const repoRoot = join(import.meta.dirname!, "..", "..");
  const artifactPath = join(repoRoot, "test_data", "artifact");
  const { app, close } = await createGraphApplication({
    artifactPath,
    rootDir: repoRoot,
    host: "127.0.0.1",
    port: 0,
  });
  const res = await app.fetch(new Request("http://localhost/api/health"));
  assertEquals(res.status, 200);
  const body = await res.json();
  assertEquals(body.status, "ok");
  assertStringIncludes(body.artifact, "test_data/artifact");
  await close();
});

Deno.test("GET /api/system returns SystemData", async () => {
  const repoRoot = join(import.meta.dirname!, "..", "..");
  const artifactPath = join(repoRoot, "test_data", "artifact");
  const { app, close } = await createGraphApplication({
    artifactPath,
    rootDir: repoRoot,
    host: "127.0.0.1",
    port: 0,
  });
  const res = await app.fetch(new Request("http://localhost/api/system"));
  assertEquals(res.status, 200);
  const body = await res.json();
  assertExists(body);
  assertEquals(body.schema, "fly-ruler.system-ir");
  assertExists(body.blocks);
  await close();
});
