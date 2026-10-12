import { assert, assertEquals } from "@std/assert";
import { join } from "@std/path";
import { DuckDBConnection } from "@duckdb/node-api";
import { createStudioApplication } from "../../server/app.ts";

async function makeModel(
  root: string,
  key: string,
  corrupt = false,
  suffix = "",
) {
  const base = join(root, `model${suffix}`);
  const model = join(base, "program");
  const systemDir = join(base, "system");
  await Deno.mkdir(model, { recursive: true });
  await Deno.mkdir(systemDir, { recursive: true });
  const ir = {
    schema: "fly-ruler.system-ir",
    name: "aircraft",
    blocks: {
      plant: {
        key: "Root.plant",
        type_id: "test.plant",
        config: {},
        inputs: {},
        outputs: {
          position: {
            name: "position",
            path: "Root.plant::position",
            dim: [1],
          },
        },
        states: {},
        discrete_states: {},
        params: {},
      },
    },
    connections: [],
    system_inputs: [],
    system_outputs: [{
      name: "x",
      path: "Root::x",
      dim: [1],
      dtype: "Float",
      signal_kind: "system_output",
    }, {
      name: "position",
      path: "Root::position",
      dim: [1],
      dtype: "Float",
      signal_kind: "system_output",
    }, {
      name: "x",
      path: "Root.plant::x",
      dim: [1],
      dtype: "Float",
      signal_kind: "system_output",
    }, {
      name: "x",
      path: "Root.other::x",
      dim: [1],
      dtype: "Float",
      signal_kind: "system_output",
    }],
    resources: {},
    subsystems: [{
      schema: "fly-ruler.system-ir",
      name: "subsystem",
      blocks: {},
      connections: [],
      system_inputs: [],
      system_outputs: [{
        name: "position",
        path: "Root.subsystem::position",
        dim: [1],
        dtype: "Float",
        signal_kind: "system_output",
      }],
      resources: {},
      subsystems: [],
    }],
  };
  const text = JSON.stringify(ir);
  await Deno.writeTextFile(join(systemDir, "system.json"), text);
  const hash = [
    ...new Uint8Array(
      await crypto.subtle.digest("SHA-256", new TextEncoder().encode(text)),
    ),
  ].map((b) => b.toString(16).padStart(2, "0")).join("");
  await Deno.writeTextFile(
    join(systemDir, "manifest.json"),
    JSON.stringify({
      schema_version: 5,
      kind: "system",
      key: `system-${key}`,
      dependencies: {},
      files: {
        system_ir: {
          path: "system.json",
          size: new TextEncoder().encode(text).length,
          checksum: corrupt ? "0".repeat(64) : hash,
        },
      },
    }),
  );
  await Deno.writeTextFile(
    join(model, "manifest.json"),
    JSON.stringify({
      schema_version: 3,
      kind: "program",
      key,
      dependencies: { system: "../system/manifest.json" },
      files: {},
    }),
  );
}

Deno.test("artifact association requires one exact artifact key and validated model snapshot", async () => {
  const tmp = await Deno.makeTempDir();
  const root = join(tmp, "root");
  await Deno.mkdir(root);
  const db = await DuckDBConnection.create();
  await db.run(
    `copy (select 0::BIGINT batch,0::BIGINT step,0.0::DOUBLE "time",1.0::DOUBLE as "y:Root::x[0]",2.0::DOUBLE as "y:position[0]",3.0::DOUBLE as "y:plant.x[0]",4.0::DOUBLE as "y:other.x[0]",5.0::DOUBLE as "y:Root.ghost::x[0]",6.0::DOUBLE as "y:position[-1]") to '${
      join(root, "flight.parquet")
    }' (format parquet)`,
  );
  db.closeSync();
  await Deno.writeTextFile(
    join(root, "flight_metadata.json"),
    JSON.stringify({ compiled_model: { artifact_key: "artifact-A" } }),
  );
  await makeModel(root, "artifact-A");
  const { app, close } = await createStudioApplication({
    rootDir: tmp,
    host: "127.0.0.1",
    port: 0,
    cacheDir: join(tmp, "cache"),
    initialPaths: [root],
  });
  const catalog =
    await (await app.fetch(new Request("http://local/api/resources"))).json();
  const source = catalog.resources.find((r: { kind: string; name: string }) =>
    r.kind === "data" && r.name === "flight.parquet"
  );
  const program = catalog.resources.find((r: { kind: string; path: string }) =>
    r.kind === "model" && r.path.endsWith("program/manifest.json")
  );
  assert(program);
  const resolution = await (await app.fetch(
    new Request(`http://local/api/artifact?sourceId=${source.id}`),
  )).json();
  assertEquals(resolution.status, "exact");
  assertEquals(resolution.modelResourceId, program.id);
  assert(resolution.modelIdentity.includes("artifact-A:"));
  const ports = await (await app.fetch(
    new Request(`http://local/api/artifact/ports?sourceId=${source.id}`),
  )).json();
  assertEquals(ports.columns["y:Root::x[0]"].portPath, "Root::x");
  assertEquals(ports.columns["y:Root::x[0]"].indices, [0]);
  assertEquals(ports.columns["y:position[0]"].portPath, "Root::position");
  assertEquals(ports.columns["y:plant.x[0]"].portPath, "Root.plant::x");
  assertEquals(ports.columns["y:other.x[0]"].portPath, "Root.other::x");
  assertEquals(ports.columns["y:Root.ghost::x[0]"], undefined);
  assertEquals(ports.columns["y:position[-1]"], undefined);
  assert(
    resolution.warnings.includes("Invalid component index: y:position[-1]"),
  );
  await close();
  await Deno.remove(tmp, { recursive: true });
});

Deno.test("invalid checksum and ambiguous exact keys remain unlinked with warnings", async () => {
  const tmp = await Deno.makeTempDir();
  const root = join(tmp, "root");
  await Deno.mkdir(root);
  const db = await DuckDBConnection.create();
  await db.run(
    `copy (select 0::BIGINT batch,0::BIGINT step,0.0::DOUBLE "time",1.0::DOUBLE as "y:Root::x[0]",2.0::DOUBLE as "y:Root.other::x[0]") to '${
      join(root, "flight.parquet")
    }' (format parquet)`,
  );
  db.closeSync();
  await Deno.writeTextFile(
    join(root, "flight_metadata.json"),
    JSON.stringify({ compiled_model: { artifact_key: "artifact-B" } }),
  );
  await makeModel(root, "artifact-B", true, "-bad");
  await makeModel(root, "artifact-B", false, "-good");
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
  const resolution = await (await app.fetch(
    new Request(`http://local/api/artifact?sourceId=${source.id}`),
  )).json();
  assertEquals(resolution.status, "unlinked");
  assert(
    resolution.warnings.some((warning: string) =>
      warning.includes("Ambiguous")
    ),
  );
  const bad = catalog.resources.find((r: { kind: string; path: string }) =>
    r.kind === "model" && r.path.includes("model-bad")
  );
  const badModel = await app.fetch(
    new Request(`http://local/api/models/${bad.id}`),
  );
  assertEquals(badModel.status, 422);
  await close();
  await Deno.remove(tmp, { recursive: true });
});
