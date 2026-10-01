import { assert, assertEquals } from "@std/assert";
import { createPinia, setActivePinia } from "pinia";
import { useSystemStore } from "../../src/stores/systemStore.ts";
import type {
  BlockData,
  GraphEdge,
  GraphNode,
  PortDecl,
  PortIr,
  SystemData,
} from "../../src/types/index.ts";

function portDecl(
  path: string,
  name: string,
  kind: PortDecl["kind"],
): PortDecl {
  return {
    name,
    path,
    kind,
    dim: [1],
    dtype: "Float",
    description: "",
    unit: "",
  };
}

function portIr(path: string, name: string): PortIr {
  return {
    name,
    path,
    dim: [1],
    dtype: "Float",
    description: "",
    unit: "",
  };
}

function block(path: string, inputs: string[], outputs: string[]): BlockData {
  return {
    key: path,
    type_id: "test",
    config: {},
    inputs: Object.fromEntries(
      inputs.map((name) => [name, portDecl(`${path}::${name}`, name, "input")]),
    ),
    outputs: Object.fromEntries(
      outputs.map((name) => [
        name,
        portDecl(`${path}::${name}`, name, "output"),
      ]),
    ),
    states: {},
    discrete_states: {},
    params: {},
    output_exprs: {},
    dynamics: {},
    next_step: {},
    constraints: {},
    effects: {},
  };
}

function sampleSystem(): SystemData {
  const plant = block("Root.plant", ["u"], ["y"]);
  plant.states.rotation_matrix = {
    ...portDecl("Root.plant::rotation_matrix", "rotation_matrix", "state"),
    dim: [3, 3],
    manifold: "SO3",
    representation: "RotationMatrix",
  };
  return {
    schema: "fly-ruler.system-ir",
    name: "Root",
    blocks: {
      "Root._expr_sum": block("Root._expr_sum", ["a"], ["y"]),
      "Root.plant": plant,
    },
    connections: [
      { src: "Root::u", dst: "Root._expr_sum::a" },
      { src: "Root._expr_sum::y", dst: "Root.plant::u" },
      { src: "Root.plant::y", dst: "Root::y" },
    ],
    system_inputs: [portIr("Root::u", "u")],
    system_outputs: [portIr("Root::y", "y")],
    resources: {},
    subsystems: [],
  };
}

Deno.test(
  "systemStore renders expression nodes as mini nodes by default",
  () => {
    setActivePinia(createPinia());
    const store = useSystemStore();
    store.system = sampleSystem();
    const nodes: GraphNode[] = store.currentNodes;
    const edges: GraphEdge[] = store.currentEdges;

    const expression = nodes.find((node) => node.id === "Root._expr_sum");

    assert(expression);
    assertEquals(expression.type, "expression");
    assertEquals(expression.data.name, "sum");
    assertEquals(expression.data.path, "Root._expr_sum");
    assertEquals(expression.data.semanticKind, "expr");
    assertEquals(expression.data.synthetic, true);
    assert(
      edges.some(
        (edge) => edge.source === "__in_u" && edge.target === "Root._expr_sum",
      ),
    );
    assert(
      edges.some(
        (edge) =>
          edge.source === "Root._expr_sum" && edge.target === "Root.plant",
      ),
    );
  },
);

Deno.test("systemStore preserves SO3 storage representation", () => {
  setActivePinia(createPinia());
  const store = useSystemStore();
  store.system = sampleSystem();

  const nodes: GraphNode[] = store.currentNodes;
  const plant = nodes.find((node) => node.id === "Root.plant");
  const rotationMatrix = plant?.data.ports.find(
    (port) => port.name === "rotation_matrix",
  );

  assert(rotationMatrix);
  assertEquals(rotationMatrix.manifold, "SO3");
  assertEquals(rotationMatrix.representation, "RotationMatrix");
});

Deno.test("systemStore renders Jacobian requests as compact JAC nodes with dependencies", () => {
  setActivePinia(createPinia());
  const store = useSystemStore();
  const system = sampleSystem();
  const jacobian = block("Root.effectiveness", [], ["value"]);
  jacobian.type_id = "Jacobian";
  jacobian.jacobian = {
    name: "effectiveness",
    scope_path: "Root",
    block_path: "Root.effectiveness",
    result_path: "Root.effectiveness::value",
    output_path: "Root.plant::y",
    wrt_path: "Root.plant::u",
    output_dim: [1],
    wrt_dim: [1],
    output_manifold: "Euclidean",
    wrt_manifold: "Euclidean",
  };
  system.blocks["Root.effectiveness"] = jacobian;
  store.system = system;

  const nodes: GraphNode[] = store.currentNodes;
  const edges: GraphEdge[] = store.currentEdges;
  const node = nodes.find((item) => item.id === "Root.effectiveness");
  assert(node);
  assertEquals(node.type, "expression");
  assertEquals(node.data.name, "effectiveness");
  assertEquals(node.data.path, "Root.effectiveness");
  assertEquals(node.data.semanticKind, "jacobian");
  assertEquals(
    node.data.ports.filter((port) => port.kind === "input").length,
    2,
  );
  assert(
    edges.some((edge) =>
      edge.source === "Root.plant" && edge.target === "Root.effectiveness" &&
      edge.targetHandle === "output"
    ),
  );
  assert(
    edges.some((edge) =>
      edge.source === "Root._expr_sum" &&
      edge.target === "Root.effectiveness" &&
      edge.targetHandle === "wrt"
    ),
  );
});

Deno.test("systemStore distinguishes compact Effect nodes from Expr nodes", () => {
  setActivePinia(createPinia());
  const store = useSystemStore();
  const system = sampleSystem();
  const effect = block(
    "Root._expr_effect_estimated_energy_height_63",
    ["value"],
    ["result"],
  );
  effect.type_id = "Effect";
  system.blocks["Root._expr_effect_estimated_energy_height_63"] = effect;
  store.system = system;

  const node = store.currentNodes.find((item: GraphNode) =>
    item.id === "Root._expr_effect_estimated_energy_height_63"
  );

  assert(node);
  assertEquals(node.type, "expression");
  assertEquals(node.data.name, "estimated_energy_height_63");
  assertEquals(node.data.semanticKind, "effect");

  store.setShowExpressionNodes(true);
  const expanded = store.currentNodes.find((item: GraphNode) =>
    item.id === node.id
  );
  assert(expanded);
  assertEquals(expanded.type, "block");
  assertEquals(expanded.data.semanticKind, "effect");
});

Deno.test("systemStore breadcrumbs use leaf names while preserving navigation paths", () => {
  setActivePinia(createPinia());
  const store = useSystemStore();
  const inner = sampleSystem();
  inner.name = "inner_loop";
  inner.system_inputs = [portIr("Root.inner_loop::u", "u")];
  inner.system_outputs = [portIr("Root.inner_loop::y", "y")];
  const nested = sampleSystem();
  nested.name = "inner_loop";
  nested.system_inputs = [portIr("Root.inner_loop.inner_loop::u", "u")];
  nested.system_outputs = [portIr("Root.inner_loop.inner_loop::y", "y")];
  inner.subsystems = [nested];
  const root = sampleSystem();
  root.subsystems = [inner];
  store.system = root;

  store.enterSubsystem("Root.inner_loop");
  store.enterSubsystem("Root.inner_loop.inner_loop");

  assertEquals(store.pathStack, [
    "Root.inner_loop",
    "Root.inner_loop.inner_loop",
  ]);
  assertEquals(store.breadcrumb, ["Root", "inner_loop", "inner_loop"]);
});

Deno.test(
  "systemStore can expand expression nodes for low-level graph debugging",
  () => {
    setActivePinia(createPinia());
    const store = useSystemStore();
    store.system = sampleSystem();
    store.setShowExpressionNodes(true);
    const nodes: GraphNode[] = store.currentNodes;
    const edges: GraphEdge[] = store.currentEdges;

    const expression = nodes.find((node) => node.id === "Root._expr_sum");

    assert(expression);
    assertEquals(expression.type, "block");
    assertEquals(edges.length, 3);
    assert(
      edges.some(
        (edge) => edge.source === "__in_u" && edge.target === "Root._expr_sum",
      ),
    );
  },
);
