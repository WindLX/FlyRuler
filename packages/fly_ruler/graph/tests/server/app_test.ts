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

Deno.test("GET /api/system preserves block and recursive system descriptions", async () => {
  const repoRoot = join(import.meta.dirname!, "..", "..");
  const fixture = JSON.parse(
    await Deno.readTextFile(join(repoRoot, "test_data", "test_system.json")),
  );
  fixture.description = "根系统说明。\n\n第二段。";
  const blockKey = Object.keys(fixture.blocks)[0];
  fixture.blocks[blockKey].description = "块说明。\n第二行。";
  fixture.subsystems = [{
    ...fixture,
    name: "child",
    description: "子系统说明。",
    subsystems: [],
  }];
  const directory = await Deno.makeTempDir();
  try {
    const content = JSON.stringify(fixture);
    await Deno.writeTextFile(join(directory, "system_ir.json"), content);
    const digest = await crypto.subtle.digest(
      "SHA-256",
      new TextEncoder().encode(content),
    );
    const checksum = Array.from(new Uint8Array(digest)).map((byte) =>
      byte.toString(16).padStart(2, "0")
    ).join("");
    await Deno.writeTextFile(
      join(directory, "manifest.json"),
      JSON.stringify({
        schema_version: 6,
        layout_version: 2,
        kind: "system",
        key: "described-system",
        metadata: {},
        dependencies: {},
        files: { system_ir: { path: "system_ir.json", checksum } },
      }),
    );
    const { app, close } = await createGraphApplication({
      artifactPath: directory,
      rootDir: repoRoot,
      host: "127.0.0.1",
      port: 0,
    });
    try {
      const response = await app.fetch(
        new Request("http://localhost/api/system"),
      );
      assertEquals(response.status, 200);
      const system = await response.json();
      assertEquals(system.description, fixture.description);
      assertEquals(
        system.blocks[blockKey].description,
        fixture.blocks[blockKey].description,
      );
      assertEquals(system.subsystems[0].description, "子系统说明。");
    } finally {
      await close();
    }
  } finally {
    await Deno.remove(directory, { recursive: true });
  }
});
