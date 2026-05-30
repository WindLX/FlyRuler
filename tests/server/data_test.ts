import { assertEquals, assertExists, assert } from "@std/assert";
import { createSystemAccess } from "../../server/data.ts";
import { join } from "@std/path";

Deno.test("createSystemAccess returns the filePath", async () => {
  const repoRoot = join(import.meta.dirname!, "..", "..");
  const filePath = join(repoRoot, "test_data", "test_system.json");
  const access = await createSystemAccess(filePath);

  assertEquals(access.filePath, join(repoRoot, "test_data", "test_system.json"));

  await access.close();
});

Deno.test("getSystem returns valid SystemData", async () => {
  const repoRoot = join(import.meta.dirname!, "..", "..");
  const filePath = join(repoRoot, "test_data", "test_system.json");

  const access = await createSystemAccess(filePath);
  const system = await access.getSystem();

  assertExists(system);
  assertEquals(typeof system.name, "string");
  assertExists(system.blocks);
  assertExists(system.subsystems);
  assertExists(system.connections);

  // Verify block structure (blocks may be in subsystems)
  assert(system.blocks.length > 0 || system.subsystems.length > 0, "should have blocks or subsystems");
  const block = system.blocks.length > 0 ? system.blocks[0] : system.subsystems[0].blocks[0];
  assertEquals(typeof block.name, "string");
  assertEquals(typeof block.type_id, "string");
  assertExists(block.definition);
  assertExists(block.definition.inputs);
  assertExists(block.definition.outputs);

  // Verify connection format (flat strings)
  if (system.connections.length > 0) {
    const conn = system.connections[0];
    assertEquals(typeof conn.src, "string");
    assertEquals(typeof conn.dst, "string");
    assert(conn.src.includes("::"), "connection src should use :: separator");
    assert(conn.dst.includes("::"), "connection dst should use :: separator");
  }

  // Verify exposed ports
  assertExists(system.exposed_inputs);
  assertExists(system.exposed_outputs);

  await access.close();
});

Deno.test("getSystem returns subsystem data", async () => {
  const repoRoot = join(import.meta.dirname!, "..", "..");
  const filePath = join(repoRoot, "test_data", "test_system.json");

  const access = await createSystemAccess(filePath);
  const system = await access.getSystem();

  assertExists(system);
  assert(system.subsystems.length > 0, "should have subsystems");
  const sub = system.subsystems[0];
  assertEquals(typeof sub.name, "string");
  assertExists(sub.blocks);
  assertExists(sub.exposed_inputs);
  assertExists(sub.exposed_outputs);

  await access.close();
});
