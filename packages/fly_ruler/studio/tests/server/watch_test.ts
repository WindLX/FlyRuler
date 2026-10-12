import { assert, assertEquals } from "@std/assert";
import { join } from "@std/path";
import { createStudioApplication } from "../../server/app.ts";
import { createResourceRegistry } from "../../server/resource_registry.ts";

Deno.test("session watcher maps metadata-only changes to the registered source ID", async () => {
  const tmp = await Deno.makeTempDir();
  const root = join(tmp, "selected");
  await Deno.mkdir(root);
  const parquet = join(root, "run.parquet");
  await Deno.copyFile(
    join(import.meta.dirname!, "test-data", "test_data.parquet"),
    parquet,
  );
  const { app, close } = await createStudioApplication({
    rootDir: tmp,
    host: "127.0.0.1",
    port: 0,
    cacheDir: join(tmp, "cache"),
    initialPaths: [root],
  });
  const catalog =
    await (await app.fetch(new Request("http://local/api/resources"))).json();
  const source = catalog.resources.find((r: { kind: string }) =>
    r.kind === "data"
  );
  const response = await app.fetch(new Request("http://local/api/events"));
  const reader = response.body!.getReader();
  const decoder = new TextDecoder();
  let pending = "";
  const nextEvent = async () => {
    const deadline = Date.now() + 5000;
    while (Date.now() < deadline) {
      const part = await reader.read();
      if (part.done) break;
      pending += decoder.decode(part.value);
      const split = pending.indexOf("\n\n");
      if (split < 0) continue;
      const block = pending.slice(0, split);
      pending = pending.slice(split + 2);
      const line = block.split("\n").find((value) =>
        value.startsWith("data: ")
      );
      if (line) {
        return JSON.parse(line.slice(6)) as { type: string; sources: string[] };
      }
    }
    throw new Error("Timed out waiting for resource event");
  };
  try {
    await Deno.writeTextFile(
      join(root, "run_metadata.json"),
      JSON.stringify({ columns: ["batch", "step", "time"] }),
    );
    let event = await nextEvent();
    while (event.type !== "catalogChanged") event = await nextEvent();
    assertEquals(event.sources, [source.id]);
    assert(await Deno.stat(parquet));
  } finally {
    await reader.cancel();
    await close();
    await Deno.remove(tmp, { recursive: true });
  }
});

Deno.test("single-file Parquet roots watch only their metadata companion and invalidate artifact cache", async () => {
  const tmp = await Deno.makeTempDir();
  const dataDir = join(tmp, "data");
  const modelDir = join(tmp, "model");
  await Deno.mkdir(dataDir);
  await Deno.mkdir(modelDir);
  const parquet = join(dataDir, "run.parquet");
  const metadata = join(dataDir, "run_metadata.json");
  const sibling = join(dataDir, "sibling.parquet");
  const manifest = join(modelDir, "manifest.json");
  await Deno.copyFile(
    join(import.meta.dirname!, "test-data", "test_data.parquet"),
    parquet,
  );
  const ir = {
    schema: "fly-ruler.system-ir",
    name: "watch-model",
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
    manifest,
    JSON.stringify({
      schema_version: 5,
      kind: "system",
      key: "watch-artifact",
      dependencies: {},
      files: { system_ir: { path: "system.json", checksum } },
    }),
  );
  await Deno.writeTextFile(
    metadata,
    JSON.stringify({ artifact_key: "watch-artifact" }),
  );
  const { app, close } = await createStudioApplication({
    rootDir: tmp,
    host: "127.0.0.1",
    port: 0,
    cacheDir: join(tmp, "cache"),
    initialPaths: [parquet, manifest],
  });
  const catalog =
    await (await app.fetch(new Request("http://local/api/resources"))).json();
  const source = catalog.resources.find((resource: { kind: string }) =>
    resource.kind === "data"
  );
  const events = await app.fetch(new Request("http://local/api/events"));
  const reader = events.body!.getReader();
  const decoder = new TextDecoder();
  let pending = "";
  const nextEvent = async () => {
    const deadline = Date.now() + 5000;
    while (Date.now() < deadline) {
      const part = await reader.read();
      if (part.done) break;
      pending += decoder.decode(part.value);
      const split = pending.indexOf("\n\n");
      if (split < 0) continue;
      const block = pending.slice(0, split);
      pending = pending.slice(split + 2);
      const line = block.split("\n").find((value) =>
        value.startsWith("data: ")
      );
      if (line) {
        return JSON.parse(line.slice(6)) as { type: string; sources: string[] };
      }
    }
    throw new Error("Timed out waiting for file-root watcher event");
  };
  const nextCatalogEvent = async () => {
    let event = await nextEvent();
    while (event.type !== "catalogChanged") event = await nextEvent();
    assertEquals(event.sources, [source.id]);
  };
  const nextResourceEvent = async () => {
    let event = await nextEvent();
    while (event.type !== "resourcesChanged") event = await nextEvent();
  };
  const artifact = async () =>
    await (await app.fetch(
      new Request(`http://local/api/artifact?sourceId=${source.id}`),
    )).json();
  try {
    assertEquals((await artifact()).status, "exact");
    await Deno.writeTextFile(
      join(modelDir, "system.json"),
      JSON.stringify({ ...ir, name: "changed-system" }),
    );
    await nextResourceEvent();
    assertEquals((await artifact()).status, "unlinked");
    await Deno.writeFile(join(modelDir, "system.json"), irBytes);
    await nextResourceEvent();
    assertEquals((await artifact()).status, "exact");

    await Deno.copyFile(parquet, sibling);
    await Deno.remove(metadata);
    await nextCatalogEvent();
    assertEquals((await artifact()).status, "unlinked");

    await Deno.writeTextFile(
      metadata,
      JSON.stringify({ artifact_key: "watch-artifact" }),
    );
    await nextCatalogEvent();
    assertEquals((await artifact()).status, "exact");
    assertEquals(
      (await (await app.fetch(new Request("http://local/api/resources")))
        .json()).resources.length,
      2,
    );

    await Deno.writeTextFile(
      metadata,
      JSON.stringify({ artifact_key: "changed-artifact" }),
    );
    await nextCatalogEvent();
    assertEquals((await artifact()).status, "unlinked");

    await Deno.remove(metadata);
    await nextCatalogEvent();
    assertEquals((await artifact()).status, "unlinked");
    assertEquals((await Deno.stat(sibling)).isFile, true);
    assertEquals(
      (await (await app.fetch(new Request("http://local/api/resources")))
        .json()).resources.length,
      2,
    );
  } finally {
    await reader.cancel();
    await close();
    await Deno.remove(tmp, { recursive: true });
  }
});

Deno.test("external script changes report only the changed registered script ID", async () => {
  const temporary = await Deno.makeTempDir();
  const selected = join(temporary, "scripts");
  await Deno.mkdir(selected);
  const entry = join(selected, "a.ts");
  await Deno.writeTextFile(entry, "export const value = 1;\n");
  await Deno.writeTextFile(join(selected, "b.ts"), "export const value = 2;\n");
  const registry = await createResourceRegistry(temporary);
  let timeout: ReturnType<typeof setTimeout> | undefined;
  try {
    const catalog = await registry.addRoots([selected]);
    const script = catalog.resources.find((resource) =>
      resource.path === entry
    );
    assert(script);
    const event = new Promise<string[]>((resolve, reject) => {
      registry.onChange((type, ids) => {
        if (type === "scriptChanged") resolve(ids);
      });
      timeout = setTimeout(
        () => reject(new Error("No script change event")),
        5000,
      );
    });
    await Deno.writeTextFile(entry, "export const value = 3;\n");
    assertEquals(await event, [script.id]);
  } finally {
    clearTimeout(timeout);
    await registry.close();
    await Deno.remove(temporary, { recursive: true });
  }
});
