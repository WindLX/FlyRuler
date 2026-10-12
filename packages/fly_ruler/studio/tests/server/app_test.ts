import { assert, assertEquals } from "@std/assert";
import { join } from "@std/path";
import { createStudioApplication } from "../../server/app.ts";
import { sampleView } from "./fixtures.ts";

async function request(
  app: { fetch: (request: Request) => Response | Promise<Response> },
  path: string,
  method = "GET",
  body?: unknown,
) {
  return await app.fetch(
    new Request(`http://localhost${path}`, {
      method,
      headers: body === undefined ? {} : { "content-type": "application/json" },
      body: body === undefined ? undefined : JSON.stringify(body),
    }),
  );
}

Deno.test("empty Studio starts without resources and explicit roots isolate same-name Parquet files", async () => {
  const tmp = await Deno.makeTempDir();
  const left = join(tmp, "left"), right = join(tmp, "right");
  await Deno.mkdir(left);
  await Deno.mkdir(right);
  const fixture = join(import.meta.dirname!, "test-data", "test_data.parquet");
  await Deno.copyFile(fixture, join(left, "same.parquet"));
  await Deno.copyFile(fixture, join(right, "same.parquet"));
  const { app, close } = await createStudioApplication({
    rootDir: tmp,
    host: "127.0.0.1",
    port: 0,
    cacheDir: join(tmp, "cache"),
  });
  const empty = await request(app, "/api/resources");
  assertEquals((await empty.json()).resources.length, 0);
  const added = await request(app, "/api/resources", "POST", {
    paths: [left, right, join(left, "same.parquet")],
  });
  const catalog = await added.json();
  assertEquals(catalog.roots.length, 3);
  assertEquals(
    catalog.resources.filter((r: { name: string }) => r.name === "same.parquet")
      .length,
    2,
  );
  const ids = catalog.resources.map((r: { id: string }) => r.id);
  assert(ids[0] !== ids[1]);
  const summary = await (await request(app, "/api/catalog")).json();
  assertEquals(summary.length, 2);
  assertEquals(new Set(summary.map((s: { id: string }) => s.id)).size, 2);
  assertEquals(
    summary.every((s: { name: string }) => s.name === "same.parquet"),
    true,
  );
  assertEquals(
    new Set(summary.map((s: { rootId: string }) => s.rootId)).size,
    2,
  );
  assertEquals(
    summary.every((s: { path: string }) => s.path.endsWith("same.parquet")),
    true,
  );
  await request(app, `/api/resources/${catalog.roots[0].id}`, "DELETE");
  assertEquals((await (await request(app, "/api/catalog")).json()).length, 2);
  await close();
  await Deno.remove(tmp, { recursive: true });
});

Deno.test("explicit file registration does not discover sibling resources and preserves missing references", async () => {
  const tmp = await Deno.makeTempDir();
  const root = join(tmp, "root");
  await Deno.mkdir(root);
  const entry = join(root, "main.ts");
  await Deno.writeTextFile(entry, "export default () => ({})");
  await Deno.writeTextFile(join(root, "helper.ts"), "export const x=1");
  const { app, close } = await createStudioApplication({
    rootDir: tmp,
    host: "127.0.0.1",
    port: 0,
    cacheDir: join(tmp, "cache"),
    initialPaths: [entry],
  });
  const catalog = await (await request(app, "/api/resources")).json();
  assertEquals(catalog.resources.length, 1);
  assertEquals(catalog.resources[0].name, "main.ts");
  const workspace = {
    version: 1,
    roots: catalog.roots,
    resources: [{
      id: "deleted",
      rootId: catalog.roots[0].id,
      relativePath: "deleted.ts",
      kind: "script",
      name: "deleted.ts",
    }],
    documents: [{
      id: "doc",
      title: "gone",
      kind: "script",
      resourceId: "deleted",
    }],
    layout: null,
    activeDocumentId: null,
  };
  await request(app, "/api/workspace", "PUT", workspace);
  assertEquals((await request(app, "/api/workspace")).status, 200);
  await close();
  await Deno.remove(tmp, { recursive: true });
});

Deno.test("browse lists only immediate non-symlink children within selected root", async () => {
  const tmp = await Deno.makeTempDir();
  const root = join(tmp, "root");
  await Deno.mkdir(join(root, "sub"), { recursive: true });
  await Deno.writeTextFile(join(root, "a.parquet"), "");
  const outside = join(tmp, "outside");
  await Deno.mkdir(outside);
  await Deno.writeTextFile(join(outside, "secret"), "");
  try {
    await Deno.symlink(outside, join(root, "link"));
  } catch (error) {
    if (!(error instanceof Deno.errors.NotSupported)) throw error;
  }
  const { app, close } = await createStudioApplication({
    rootDir: tmp,
    host: "127.0.0.1",
    port: 0,
    cacheDir: join(tmp, "cache"),
    initialPaths: [root],
  });
  const listing =
    await (await request(app, `/api/browse?path=${encodeURIComponent(root)}`))
      .json();
  assertEquals(
    listing.entries.some((e: { name: string }) => e.name === "link"),
    false,
  );
  assertEquals(listing.entries.length, 2);
  assertEquals(listing.recent[0], root);
  const outsideListing = await (await request(
    app,
    `/api/browse?path=${encodeURIComponent(outside)}`,
  ))
    .json();
  assertEquals(outsideListing.recent[0], outside);
  await close();
  await Deno.remove(tmp, { recursive: true });
});

Deno.test("model manifest validates schema and exact system IR checksum", async () => {
  const tmp = await Deno.makeTempDir();
  const root = join(tmp, "model");
  await Deno.mkdir(root);
  const ir = {
    schema: "fly-ruler.system-ir",
    name: "demo",
    blocks: {},
    connections: [],
    system_inputs: [],
    system_outputs: [],
    resources: {},
    subsystems: [],
  };
  const irPath = join(root, "system.json");
  await Deno.writeTextFile(irPath, JSON.stringify(ir));
  const digest = [
    ...new Uint8Array(
      await crypto.subtle.digest(
        "SHA-256",
        new TextEncoder().encode(JSON.stringify(ir)),
      ),
    ),
  ].map((b) => b.toString(16).padStart(2, "0")).join("");
  await Deno.writeTextFile(
    join(root, "manifest.json"),
    JSON.stringify({
      schema_version: 5,
      kind: "system",
      key: "artifact-A",
      dependencies: {},
      files: { system_ir: { path: "system.json", checksum: digest } },
    }),
  );
  const { app, close } = await createStudioApplication({
    rootDir: tmp,
    host: "127.0.0.1",
    port: 0,
    cacheDir: join(tmp, "cache"),
    initialPaths: [root],
  });
  const resources =
    (await (await request(app, "/api/resources")).json()).resources;
  const model = resources.find((r: { kind: string }) => r.kind === "model");
  const snapshot = await (await request(app, `/api/models/${model.id}`)).json();
  assert(snapshot.identity.startsWith("artifact-A:"));
  assertEquals(snapshot.system.name, "demo");
  await close();
  await Deno.remove(tmp, { recursive: true });
});

Deno.test("plot import explicitly migrates old source ids", async () => {
  const tmp = await Deno.makeTempDir();
  const root = join(tmp, "root");
  await Deno.mkdir(root);
  await Deno.copyFile(
    join(import.meta.dirname!, "test-data", "test_data.parquet"),
    join(root, "test_data.parquet"),
  );
  const { app, close } = await createStudioApplication({
    rootDir: tmp,
    host: "127.0.0.1",
    port: 0,
    cacheDir: join(tmp, "cache"),
    initialPaths: [root],
  });
  const roots = (await (await request(app, "/api/resources")).json()).roots;
  const migrated = await request(app, "/api/workspace/import-plot", "POST", {
    view: sampleView(),
    rootId: roots[0].id,
  });
  assertEquals(migrated.status, 200);
  await close();
  await Deno.remove(tmp, { recursive: true });
});
