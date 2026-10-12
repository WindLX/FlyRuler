import { assert, assertEquals } from "@std/assert";
import { join } from "@std/path";
import { createStudioApplication } from "../../server/app.ts";

Deno.test("registered script files use resource IDs, atomic revisions and readonly type files", async () => {
  const root = await Deno.makeTempDir();
  await Deno.writeTextFile(join(root, "main.ts"), "export default () => ({})");
  await Deno.writeTextFile(join(root, "helper.ts"), "export const value = 1");
  await Deno.writeTextFile(
    join(root, "plot-api.ts"),
    "export type PlotScript = unknown",
  );
  await Deno.writeTextFile(
    join(root, "index.d.ts"),
    "export type Api = string",
  );
  const { app, close } = await createStudioApplication({
    rootDir: root,
    host: "127.0.0.1",
    port: 0,
    cacheDir: join(root, "cache"),
    initialPaths: [root],
  });
  const get = async (url: string) =>
    await app.fetch(new Request(`http://local${url}`));
  const put = async (body: unknown) =>
    await app.fetch(
      new Request("http://local/api/script/file", {
        method: "PUT",
        headers: { "content-type": "application/json" },
        body: JSON.stringify(body),
      }),
    );
  try {
    const catalog = await (await get("/api/resources")).json();
    const main = catalog.resources.find((r: { name: string }) =>
      r.name === "main.ts"
    );
    const helper = catalog.resources.find((r: { name: string }) =>
      r.name === "helper.ts"
    );
    const api = catalog.resources.find((r: { name: string }) =>
      r.name === "plot-api.ts"
    );
    const files = await (await get(`/api/script/files?scriptId=${main.id}`))
      .json();
    assertEquals(files.entry, main.id);
    assert(files.files.includes(helper.id));
    const current = await (await get(`/api/script/file?id=${helper.id}`))
      .json();
    assertEquals(
      (await put({
        id: helper.id,
        content: "// changed",
        revision: current.revision,
      })).status,
      200,
    );
    assertEquals(
      await Deno.readTextFile(join(root, "helper.ts")),
      "// changed",
    );
    assertEquals(
      (await put({
        id: helper.id,
        content: "// stale",
        revision: current.revision,
      })).status,
      409,
    );
    const readonly = await (await get(`/api/script/file?id=${api.id}`)).json();
    assertEquals(readonly.readonly, true);
    assertEquals(
      (await put({
        id: api.id,
        content: "overwrite",
        revision: readonly.revision,
      })).status,
      403,
    );
    assertEquals((await get("/api/script/file?id=unknown")).status, 404);
    const declaration = catalog.resources.find((r: { name: string }) =>
      r.name === "index.d.ts"
    );
    assertEquals(
      (await (await get(`/api/script/file?id=${declaration.id}`)).json())
        .readonly,
      true,
    );
  } finally {
    await close();
    await Deno.remove(root, { recursive: true });
  }
});

Deno.test("single-file roots register only parsed local imports and keep entry files editable", async () => {
  const root = await Deno.makeTempDir();
  const scripts = join(root, "scripts");
  const shared = join(root, "shared");
  await Deno.mkdir(scripts);
  await Deno.mkdir(shared);
  const entry = join(scripts, "index.ts");
  await Deno.writeTextFile(
    entry,
    'import { value } from "../shared/helper.ts";\nimport type { Shape } from "../shared/types.d.ts";\nexport default (): Shape => ({ value });',
  );
  await Deno.writeTextFile(join(shared, "helper.ts"), "export const value = 1");
  await Deno.writeTextFile(
    join(shared, "types.d.ts"),
    "export type Shape = { value: number }",
  );
  await Deno.writeTextFile(
    join(scripts, "unimported.ts"),
    "export const sibling = 1",
  );
  const { app, close } = await createStudioApplication({
    rootDir: root,
    host: "127.0.0.1",
    port: 0,
    cacheDir: join(root, "cache"),
    initialPaths: [entry],
  });
  const get = async (url: string) =>
    await app.fetch(new Request(`http://local${url}`));
  const put = async (body: unknown) =>
    await app.fetch(
      new Request(
        "http://local/api/script/file",
        {
          method: "PUT",
          headers: { "content-type": "application/json" },
          body: JSON.stringify(body),
        },
      ),
    );
  try {
    const catalog = await (await get("/api/resources")).json();
    assertEquals(
      catalog.resources.map((r: { name: string }) => r.name).sort(),
      [
        "helper.ts",
        "index.ts",
        "types.d.ts",
      ],
    );
    assertEquals(
      catalog.resources.find((r: { name: string }) => r.name === "helper.ts")
        .relativePath,
      "../shared/helper.ts",
    );
    const script = catalog.resources.find((r: { name: string }) =>
      r.name === "index.ts"
    );
    const helper = catalog.resources.find((r: { name: string }) =>
      r.name === "helper.ts"
    );
    const types = catalog.resources.find((r: { name: string }) =>
      r.name === "types.d.ts"
    );
    const files = await (await get(`/api/script/files?scriptId=${script.id}`))
      .json();
    assertEquals(
      new Set(files.files),
      new Set([script.id, helper.id, types.id]),
    );
    const entryFile = await (await get(`/api/script/file?id=${script.id}`))
      .json();
    assertEquals(entryFile.readonly, false);
    assertEquals(
      (await put({
        id: script.id,
        content: "// edit",
        revision: entryFile.revision,
      })).status,
      200,
    );
    const currentHelper = await (await get(`/api/script/file?id=${helper.id}`))
      .json();
    assertEquals(
      (await put({
        id: helper.id,
        content: "// helper edit",
        revision: currentHelper.revision,
      })).status,
      200,
    );
    assertEquals(
      await Deno.readTextFile(join(shared, "helper.ts")),
      "// helper edit",
    );
    assertEquals(
      (await put({
        id: helper.id,
        content: "// stale",
        revision: currentHelper.revision,
      })).status,
      409,
    );
    const declaration = await (await get(`/api/script/file?id=${types.id}`))
      .json();
    assertEquals(declaration.readonly, true);
    assertEquals(
      (await put({
        id: types.id,
        content: "// forbidden",
        revision: declaration.revision,
      })).status,
      403,
    );
  } finally {
    await close();
    await Deno.remove(root, { recursive: true });
  }
});

Deno.test("relocating a file root to a renamed entry preserves root and resource identities", async () => {
  const root = await Deno.makeTempDir();
  const entry = join(root, "old-entry.ts");
  const renamed = join(root, "new-entry.ts");
  await Deno.writeTextFile(
    entry,
    'import { helper } from "./helper.ts"; export default helper;',
  );
  await Deno.writeTextFile(
    join(root, "helper.ts"),
    "export const helper = () => ({})",
  );
  const { app, close } = await createStudioApplication({
    rootDir: root,
    host: "127.0.0.1",
    port: 0,
    cacheDir: join(root, "cache"),
    initialPaths: [entry],
  });
  try {
    const catalog = await (await app.fetch(
      new Request("http://local/api/resources"),
    )).json();
    const entryResource = catalog.resources.find((resource: { name: string }) =>
      resource.name === "old-entry.ts"
    );
    const helper = catalog.resources.find((resource: { name: string }) =>
      resource.name === "helper.ts"
    );
    const rootId = catalog.roots[0].id;
    await app.fetch(
      new Request("http://local/api/workspace", {
        method: "PUT",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({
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
          documents: [{
            id: "script-doc",
            title: "Entry",
            kind: "script",
            resourceId: entryResource.id,
          }],
          layout: null,
          activeDocumentId: "script-doc",
        }),
      }),
    );
    await Deno.copyFile(entry, renamed);
    const response = await app.fetch(
      new Request(
        `http://local/api/resources/${rootId}`,
        {
          method: "PATCH",
          headers: { "content-type": "application/json" },
          body: JSON.stringify({ path: renamed }),
        },
      ),
    );
    assertEquals(response.status, 200);
    const next = await response.json();
    assertEquals(next.roots[0].id, rootId);
    const updatedEntry = next.resources.find((resource: { id: string }) =>
      resource.id === entryResource.id
    );
    assertEquals(updatedEntry.name, "new-entry.ts");
    assertEquals(updatedEntry.relativePath, "new-entry.ts");
    assert(
      next.resources.some((resource: { id: string }) =>
        resource.id === helper.id
      ),
    );
    const workspace = await (await app.fetch(
      new Request("http://local/api/workspace"),
    )).json();
    assertEquals(workspace.workspace.documents[0].resourceId, entryResource.id);
  } finally {
    await close();
    await Deno.remove(root, { recursive: true });
  }
});
