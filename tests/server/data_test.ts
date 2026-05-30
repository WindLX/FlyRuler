import { assertEquals, assertExists, assert } from "@std/assert";
import { createSystemAccess, SystemGraph } from "../../server/data.ts";
import { join, fromFileUrl } from "@std/path";

Deno.test("createSystemAccess returns the dataDir", async () => {
  const tmpDir = await Deno.makeTempDir({ prefix: "fr-graph-data-test-" });
  const access = await createSystemAccess(tmpDir);

  assertEquals(access.dataDir, join(tmpDir));

  await access.close();
  await Deno.remove(tmpDir, { recursive: true });
});

Deno.test("getSystemGraph returns null when no JSON file exists", async () => {
  const tmpDir = await Deno.makeTempDir({ prefix: "fr-graph-data-test-" });
  const access = await createSystemAccess(tmpDir);

  const graph = await access.getSystemGraph();
  assertEquals(graph, null);

  await access.close();
  await Deno.remove(tmpDir, { recursive: true });
});

Deno.test("getSystemGraph parses test_system.json and returns valid graph", async () => {
  // Use the project's test_data directory
  const repoRoot = join(import.meta.dirname!, "..", "..");
  const dataDir = join(repoRoot, "test_data");

  const access = await createSystemAccess(dataDir);
  const graph = await access.getSystemGraph() as SystemGraph;

  assertExists(graph);
  assertEquals(typeof graph.name, "string");
  assertExists(graph.nodes);
  assertExists(graph.edges);
  assertExists(graph.raw);

  // Verify nodes were created
  assert(graph.nodes.length > 0, "should have at least one node");

  // Check node types
  const blockNodes = graph.nodes.filter((n) => n.type === "block");
  const subNodes = graph.nodes.filter((n) => n.type === "subsystem");
  const inNodes = graph.nodes.filter((n) => n.type === "exposedInput");
  const outNodes = graph.nodes.filter((n) => n.type === "exposedOutput");

  // The test system has 3 blocks (RefSource, PID, Plant)
  assert(blockNodes.length >= 1, "should have block nodes");

  // Check edges connect valid nodes
  const nodeIds = new Set(graph.nodes.map((n) => n.id));
  for (const edge of graph.edges) {
    assert(nodeIds.has(edge.source), `edge source ${edge.source} not in nodes`);
    assert(nodeIds.has(edge.target), `edge target ${edge.target} not in nodes`);
  }

  // Auto-layout should assign non-zero positions to unpositioned nodes
  for (const node of graph.nodes) {
    assertExists(node.position);
    assert(typeof node.position.x === "number");
    assert(typeof node.position.y === "number");
  }

  await access.close();
});

Deno.test("getRawSystem returns parsed SystemData", async () => {
  const repoRoot = join(import.meta.dirname!, "..", "..");
  const dataDir = join(repoRoot, "test_data");

  const access = await createSystemAccess(dataDir);
  const raw = await access.getRawSystem();

  assertExists(raw);
  assertEquals(typeof raw.name, "string");
  assertExists(raw.blocks);
  assertExists(raw.subsystems);
  assertExists(raw.connections);

  await access.close();
});
