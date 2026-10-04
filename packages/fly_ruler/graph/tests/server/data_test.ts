import { assert, assertEquals, assertExists } from "@std/assert";
import { join } from "@std/path";
import { createSystemAccess } from "../../server/data.ts";

Deno.test("createSystemAccess resolves the system artifact", async () => {
  const repoRoot = join(import.meta.dirname!, "..", "..");
  const artifactPath = join(repoRoot, "test_data", "artifact");
  const access = await createSystemAccess(artifactPath);
  assertEquals(
    access.systemPath,
    artifactPath,
  );
  await access.close();
});

Deno.test("getSystem returns valid SystemData", async () => {
  const repoRoot = join(import.meta.dirname!, "..", "..");
  const artifactPath = join(repoRoot, "test_data", "artifact");
  const access = await createSystemAccess(artifactPath);
  const system = await access.getSystem();
  assertExists(system);
  assertEquals(system.schema, "fly-ruler.system-ir");
  assert(Object.keys(system.blocks).length > 0, "should have blocks");
  const block = Object.values(system.blocks)[0];
  assertEquals(typeof block.key, "string");
  assertEquals(typeof block.type_id, "string");
  assertExists(block.inputs);
  assertExists(block.outputs);
  assertExists(block.states);
  assertExists(block.discrete_states);
  assertExists(block.params);
  assertExists(block.output_exprs);
  assertExists(block.dynamics);
  assertExists(block.next_step);
  assertExists(block.constraints);
  assertExists(block.effects);
  assertExists(system.system_inputs);
  assertExists(system.system_outputs);
  assertExists(system.subsystems);
  await access.close();
});

Deno.test("createSystemAccess follows plan, backend, native, and project manifests", async () => {
  const repoRoot = join(import.meta.dirname!, "..", "..");
  const artifactPath = join(repoRoot, "test_data", "artifact");
  const temporary = await Deno.makeTempDir();
  try {
    const backend = join(temporary, "backend");
    const plan = join(temporary, "plan");
    const native = join(temporary, "native");
    const project = join(temporary, "project");
    await Deno.mkdir(backend);
    await Deno.mkdir(plan);
    await Deno.mkdir(native);
    await Deno.mkdir(project);
    await Deno.writeTextFile(
      join(plan, "manifest.json"),
      JSON.stringify({
        schema_version: 4,
        kind: "plan",
        key: "plan-key",
        metadata: {},
        dependencies: {
          system: join(artifactPath, "system", "manifest.json"),
        },
        files: {},
      }),
    );
    await Deno.writeTextFile(
      join(backend, "manifest.json"),
      JSON.stringify({
        schema_version: 4,
        kind: "program",
        key: "backend-key",
        metadata: {},
        dependencies: { plan: join(plan, "manifest.json") },
        files: {},
      }),
    );
    await Deno.writeTextFile(
      join(native, "manifest.json"),
      JSON.stringify({
        schema_version: 4,
        kind: "native",
        key: "native-key",
        metadata: {},
        dependencies: { backend: join(backend, "manifest.json") },
        files: {},
      }),
    );
    await Deno.writeTextFile(
      join(project, "manifest.json"),
      JSON.stringify({
        schema_version: 4,
        kind: "project",
        key: "project-key",
        metadata: {},
        dependencies: { backend: join(backend, "manifest.json") },
        files: {},
      }),
    );

    for (const entry of [plan, backend, native, project]) {
      const access = await createSystemAccess(entry);
      assertEquals(access.systemPath, artifactPath);
      await access.close();
    }
  } finally {
    await Deno.remove(temporary, { recursive: true });
  }
});

Deno.test("createSystemAccess selects the newest artifact below a build root", async () => {
  const repoRoot = join(import.meta.dirname!, "..", "..");
  const fixtureSystem = join(repoRoot, "test_data", "artifact", "system");
  const temporary = await Deno.makeTempDir();
  try {
    const oldSystem = join(temporary, "Root", "old-key", "system");
    const newSystem = join(temporary, "Root", "new-key", "system");
    await Deno.mkdir(oldSystem, { recursive: true });
    await Deno.mkdir(newSystem, { recursive: true });
    const manifest = JSON.parse(
      await Deno.readTextFile(join(fixtureSystem, "manifest.json")),
    );
    manifest.files.system_ir.path = "system_ir.json";
    for (const system of [oldSystem, newSystem]) {
      await Deno.writeTextFile(
        join(system, "manifest.json"),
        JSON.stringify(manifest),
      );
      await Deno.copyFile(
        join(repoRoot, "test_data", "test_system.json"),
        join(system, "system_ir.json"),
      );
    }
    await Deno.utime(
      join(oldSystem, "manifest.json"),
      new Date("2026-01-01T00:00:00Z"),
      new Date("2026-01-01T00:00:00Z"),
    );
    await Deno.utime(
      join(newSystem, "manifest.json"),
      new Date("2026-01-02T00:00:00Z"),
      new Date("2026-01-02T00:00:00Z"),
    );

    const access = await createSystemAccess(temporary);
    assertEquals(access.artifactPath, newSystem);
    assertEquals(access.systemPath, join(temporary, "Root", "new-key"));
    await access.close();
  } finally {
    await Deno.remove(temporary, { recursive: true });
  }
});

Deno.test("createSystemAccess explains an explicitly selected legacy schema", async () => {
  const temporary = await Deno.makeTempDir();
  try {
    await Deno.writeTextFile(
      join(temporary, "manifest.json"),
      JSON.stringify({ schema_version: 1, kind: "system" }),
    );
    let message = "";
    try {
      await createSystemAccess(temporary);
    } catch (error) {
      message = error instanceof Error ? error.message : String(error);
    }
    assert(message.includes("schema 1"));
    assert(message.includes("expected schema 2, 3, 4 or 5"));
    assert(message.includes("Recompile the model"));
  } finally {
    await Deno.remove(temporary, { recursive: true });
  }
});

Deno.test("createSystemAccess opens a relocated self-contained runtime bundle", async () => {
  const fixtureRoot = join(import.meta.dirname!, "..", "..", "test_data");
  const temporary = await Deno.makeTempDir();
  try {
    const model = join(temporary, "model");
    await Deno.mkdir(model);
    const manifest = JSON.parse(
      await Deno.readTextFile(
        join(fixtureRoot, "artifact", "system", "manifest.json"),
      ),
    );
    manifest.kind = "bundle";
    manifest.dependencies = {};
    manifest.files.system_ir.path = "model/system_ir.json";
    await Deno.copyFile(
      join(fixtureRoot, "test_system.json"),
      join(model, "system_ir.json"),
    );
    await Deno.writeTextFile(
      join(temporary, "manifest.json"),
      JSON.stringify(manifest),
    );
    const access = await createSystemAccess(temporary);
    assertEquals(access.systemPath, temporary);
    assertEquals(access.getSystem().schema, "fly-ruler.system-ir");
    await access.close();
  } finally {
    await Deno.remove(temporary, { recursive: true });
  }
});

Deno.test("createSystemAccess loads manifests declaring schema 2, 3, 4 and 5", async () => {
  const repoRoot = join(import.meta.dirname!, "..", "..");
  const temporary = await Deno.makeTempDir();
  try {
    for (const schemaVersion of [2, 3, 4, 5]) {
      const system = join(temporary, `schema-${schemaVersion}`, "system");
      await Deno.mkdir(system, { recursive: true });
      // 只声明三个必需字段，省略 metadata、dependencies、size 与 checksum，
      // 以证明旧清单缺少可选字段时同样可以打开。
      await Deno.writeTextFile(
        join(system, "manifest.json"),
        JSON.stringify({
          schema_version: schemaVersion,
          kind: "system",
          key: `key-${schemaVersion}`,
          files: { system_ir: { path: "system_ir.json" } },
        }),
      );
      await Deno.copyFile(
        join(repoRoot, "test_data", "test_system.json"),
        join(system, "system_ir.json"),
      );

      const access = await createSystemAccess(system);
      assertEquals(
        access.systemPath,
        join(temporary, `schema-${schemaVersion}`),
      );
      assertEquals(access.getSystem().schema, "fly-ruler.system-ir");
      await access.close();
    }
  } finally {
    await Deno.remove(temporary, { recursive: true });
  }
});

Deno.test("createSystemAccess requires key, kind and files.system_ir.path", async () => {
  const temporary = await Deno.makeTempDir();
  try {
    // schema 版本受支持、kind 合法，但缺少 files.system_ir.path 这个必需字段。
    await Deno.writeTextFile(
      join(temporary, "manifest.json"),
      JSON.stringify({
        schema_version: 2,
        kind: "system",
        key: "missing-system-ir",
      }),
    );
    let message = "";
    try {
      await createSystemAccess(temporary);
    } catch (error) {
      message = error instanceof Error ? error.message : String(error);
    }
    assert(message.includes("Unsupported FlyRuler system artifact"));
  } finally {
    await Deno.remove(temporary, { recursive: true });
  }
});

Deno.test("createSystemAccess still verifies a declared checksum", async () => {
  const repoRoot = join(import.meta.dirname!, "..", "..");
  const temporary = await Deno.makeTempDir();
  try {
    const system = join(temporary, "system");
    await Deno.mkdir(system, { recursive: true });
    // 声明了 checksum 就必须比对：可选字段不等于跳过完整性校验。
    await Deno.writeTextFile(
      join(system, "manifest.json"),
      JSON.stringify({
        schema_version: 3,
        kind: "system",
        key: "checksum-mismatch",
        files: {
          system_ir: {
            path: "system_ir.json",
            checksum: "0".repeat(64),
          },
        },
      }),
    );
    await Deno.copyFile(
      join(repoRoot, "test_data", "test_system.json"),
      join(system, "system_ir.json"),
    );

    let message = "";
    try {
      await createSystemAccess(system);
    } catch (error) {
      message = error instanceof Error ? error.message : String(error);
    }
    assert(message.includes("checksum mismatch"));
  } finally {
    await Deno.remove(temporary, { recursive: true });
  }
});
