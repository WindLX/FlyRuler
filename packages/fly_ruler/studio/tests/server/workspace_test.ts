import { assert, assertEquals } from "@std/assert";
import { join } from "@std/path";
import { createStudioApplication } from "../../server/app.ts";
import { sampleView } from "./fixtures.ts";

Deno.test("workspace file stores relative roots and restores registrations while preserving missing references", async () => {
  const temp = await Deno.makeTempDir();
  const root = join(temp, "data");
  await Deno.mkdir(root);
  const source = join(root, "flight.parquet");
  await Deno.writeTextFile(source, "placeholder");
  const file = join(temp, "saved", "workspace.json");
  const cache = join(temp, "cache");
  const first = await createStudioApplication({
    rootDir: temp,
    host: "127.0.0.1",
    port: 0,
    cacheDir: cache,
    initialPaths: [root],
  });
  const resources =
    (await (await first.app.fetch(new Request("http://local/api/resources")))
      .json()).resources;
  const id = resources[0].id;
  const workspace = {
    version: 1,
    roots:
      (await (await first.app.fetch(new Request("http://local/api/resources")))
        .json()).roots,
    resources: [{
      id,
      rootId: resources[0].rootId,
      relativePath: resources[0].relativePath,
      kind: resources[0].kind,
      name: resources[0].name,
    }],
    documents: [{ id: "doc", title: "Plot", kind: "script", resourceId: id }],
    layout: null,
    activeDocumentId: "doc",
  };
  await first.app.fetch(
    new Request("http://local/api/workspace/save-file", {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ path: file, workspace }),
    }),
  );
  const serialized = JSON.parse(await Deno.readTextFile(file));
  assertEquals(serialized.roots[0].path, "../data");
  await first.close();
  await Deno.remove(source);
  const second = await createStudioApplication({
    rootDir: temp,
    host: "127.0.0.1",
    port: 0,
    cacheDir: join(temp, "other-cache"),
  });
  const loaded = await second.app.fetch(
    new Request("http://local/api/workspace/load-file", {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ path: file }),
    }),
  );
  assertEquals(loaded.status, 200);
  const catalog =
    await (await second.app.fetch(new Request("http://local/api/resources")))
      .json();
  assertEquals(catalog.roots.length, 1);
  assertEquals(
    catalog.resources.some((r: { id: string; missing: boolean }) =>
      r.id === id && r.missing
    ),
    true,
  );
  await second.close();
  await Deno.remove(temp, { recursive: true });
});

Deno.test("moving a project preserves saved resource IDs and curve queries", async () => {
  const original = await Deno.makeTempDir();
  const project = join(original, "project");
  const data = join(project, "data");
  await Deno.mkdir(data, { recursive: true });
  const fixture = join(import.meta.dirname!, "test-data", "test_data.parquet");
  await Deno.copyFile(fixture, join(data, "test_data.parquet"));
  const { app, close } = await createStudioApplication({
    rootDir: project,
    host: "127.0.0.1",
    port: 0,
    cacheDir: join(original, "cache"),
    initialPaths: [data],
  });
  const catalog =
    await (await app.fetch(new Request("http://local/api/resources"))).json();
  const source = catalog.resources[0];
  const workspace = {
    version: 1,
    roots: catalog.roots,
    resources: [{
      id: source.id,
      rootId: source.rootId,
      relativePath: source.relativePath,
      kind: source.kind,
      name: source.name,
    }],
    documents: [{
      id: "plot",
      title: "Flight",
      kind: "plot",
      view: sampleView(source.id),
      dirty: false,
    }],
    layout: null,
    activeDocumentId: "plot",
  };
  const workspaceFile = join(project, "workspace.json");
  await app.fetch(
    new Request("http://local/api/workspace/save-file", {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ path: workspaceFile, workspace }),
    }),
  );
  await close();
  const moved = await Deno.makeTempDir();
  const movedProject = join(moved, "moved-project");
  await Deno.mkdir(join(movedProject, "data"), { recursive: true });
  await Deno.copyFile(
    join(data, "test_data.parquet"),
    join(movedProject, "data", "test_data.parquet"),
  );
  await Deno.copyFile(workspaceFile, join(movedProject, "workspace.json"));
  const second = await createStudioApplication({
    rootDir: movedProject,
    host: "127.0.0.1",
    port: 0,
    cacheDir: join(moved, "cache"),
  });
  const loaded = await second.app.fetch(
    new Request("http://local/api/workspace/load-file", {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ path: join(movedProject, "workspace.json") }),
    }),
  );
  assertEquals(loaded.status, 200);
  const restored =
    (await (await second.app.fetch(new Request("http://local/api/resources")))
      .json()).resources;
  assertEquals(restored[0].id, source.id);
  const query = await second.app.fetch(
    new Request("http://local/api/series/query", {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({
        selections: [{ sourceId: source.id, batch: 0, column: "y:position" }],
      }),
    }),
  );
  assertEquals(query.status, 200);
  assertEquals((await query.json()).series[0].points.length > 0, true);
  const workspaceResponse =
    await (await second.app.fetch(new Request("http://local/api/workspace")))
      .json();
  assertEquals(
    workspaceResponse.workspace.documents[0].view.runs[0].sourceId,
    source.id,
  );
  await second.close();
  await Deno.remove(original, { recursive: true });
  await Deno.remove(moved, { recursive: true });
});

Deno.test("a missing workspace root can be explicitly relocated without changing document or resource IDs", async () => {
  const temp = await Deno.makeTempDir();
  const project = join(temp, "project");
  const dataDir = join(project, "data");
  const scriptDir = join(project, "scripts");
  const modelDir = join(project, "model");
  await Deno.mkdir(dataDir, { recursive: true });
  await Deno.mkdir(scriptDir);
  await Deno.mkdir(modelDir);
  await Deno.copyFile(
    join(import.meta.dirname!, "test-data", "test_data.parquet"),
    join(dataDir, "flight.parquet"),
  );
  await Deno.writeTextFile(
    join(scriptDir, "entry.ts"),
    'import { helper } from "./helper.ts"; export default () => helper;',
  );
  await Deno.writeTextFile(
    join(scriptDir, "helper.ts"),
    "export const helper = () => ({})",
  );
  const ir = {
    schema: "fly-ruler.system-ir",
    name: "relocated-model",
    blocks: {},
    connections: [],
    system_inputs: [],
    system_outputs: [],
    resources: {},
    subsystems: [],
  };
  const irBytes = new TextEncoder().encode(JSON.stringify(ir));
  const checksum = [
    ...new Uint8Array(await crypto.subtle.digest("SHA-256", irBytes)),
  ]
    .map((value) => value.toString(16).padStart(2, "0"))
    .join("");
  await Deno.writeFile(join(modelDir, "system.json"), irBytes);
  await Deno.writeTextFile(
    join(modelDir, "manifest.json"),
    JSON.stringify({
      schema_version: 5,
      kind: "system",
      key: "relocated-artifact",
      dependencies: {},
      files: { system_ir: { path: "system.json", checksum } },
    }),
  );
  const cache = join(temp, "cache");
  const first = await createStudioApplication({
    rootDir: temp,
    host: "127.0.0.1",
    port: 0,
    cacheDir: cache,
    initialPaths: [project],
  });
  const catalog =
    await (await first.app.fetch(new Request("http://local/api/resources")))
      .json();
  const root = catalog.roots[0];
  const source = catalog.resources.find((resource: { kind: string }) =>
    resource.kind === "data"
  );
  const script = catalog.resources.find((resource: { name: string }) =>
    resource.name === "entry.ts"
  );
  const model = catalog.resources.find((resource: { kind: string }) =>
    resource.kind === "model"
  );
  const workspace = {
    version: 1,
    roots: catalog.roots,
    resources: catalog.resources.map((
      { id, rootId, relativePath, kind, name }: {
        id: string;
        rootId: string;
        relativePath: string;
        kind: "data" | "script" | "model";
        name: string;
      },
    ) => ({ id, rootId, relativePath, kind, name })),
    documents: [
      {
        id: "plot-doc",
        title: "Plot",
        kind: "plot",
        view: sampleView(source.id),
        dirty: false,
      },
      {
        id: "script-doc",
        title: "Script",
        kind: "script",
        resourceId: script.id,
      },
      {
        id: "model-doc",
        title: "Model",
        kind: "model",
        resourceId: model.id,
        pathStack: [],
      },
    ],
    layout: null,
    activeDocumentId: "plot-doc",
  };
  const workspaceFile = join(temp, "workspace.json");
  await first.app.fetch(
    new Request("http://local/api/workspace/save-file", {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ path: workspaceFile, workspace }),
    }),
  );
  await first.close();
  const relocated = join(temp, "relocated-project");
  await Deno.rename(project, relocated);

  const restoredCache = join(temp, "restored-cache");
  const second = await createStudioApplication({
    rootDir: temp,
    host: "127.0.0.1",
    port: 0,
    cacheDir: restoredCache,
  });
  const load = await second.app.fetch(
    new Request("http://local/api/workspace/load-file", {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ path: workspaceFile }),
    }),
  );
  assertEquals(load.status, 200);
  const before = await load.json();
  assert(before.warnings.length > 0);
  const move = await second.app.fetch(
    new Request(`http://local/api/resources/${root.id}`, {
      method: "PATCH",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ path: relocated }),
    }),
  );
  assertEquals(move.status, 200);
  assertEquals(
    (await Deno.stat(join(restoredCache, "workspace.json"))).isFile,
    true,
  );
  const afterCatalog = await move.json();
  assertEquals(afterCatalog.roots[0].id, root.id);
  assertEquals(
    new Set(afterCatalog.resources.map((item: { id: string }) => item.id)),
    new Set(catalog.resources.map((item: { id: string }) => item.id)),
  );
  assertEquals(
    (await second.app.fetch(
      new Request(`http://local/api/script/file?id=${script.id}`),
    )).status,
    200,
  );
  assertEquals(
    (await second.app.fetch(new Request(`http://local/api/models/${model.id}`)))
      .status,
    200,
  );
  const query = await second.app.fetch(
    new Request("http://local/api/series/query", {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({
        selections: [{ sourceId: source.id, batch: 0, column: "y:position" }],
      }),
    }),
  );
  assertEquals(query.status, 200);
  const restored =
    await (await second.app.fetch(new Request("http://local/api/workspace")))
      .json();
  assertEquals(
    restored.workspace.documents.map((doc: { id: string }) => doc.id),
    ["plot-doc", "script-doc", "model-doc"],
  );
  await second.close();
  await Deno.remove(temp, { recursive: true });
});
