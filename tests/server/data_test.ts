import { assert, assertEquals, assertExists } from "@std/assert";
import { join } from "@std/path";
import { createSystemAccess } from "../../server/data.ts";

Deno.test("createSystemAccess returns the filePath", async () => {
  const repoRoot = join(import.meta.dirname!, "..", "..");
  const filePath = join(repoRoot, "test_data", "test_system.json");
  const access = await createSystemAccess(filePath);
  assertEquals(
    access.filePath,
    join(repoRoot, "test_data", "test_system.json"),
  );
  await access.close();
});

Deno.test("getSystem returns valid SystemData", async () => {
  const repoRoot = join(import.meta.dirname!, "..", "..");
  const filePath = join(repoRoot, "test_data", "test_system.json");
  const access = await createSystemAccess(filePath);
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
