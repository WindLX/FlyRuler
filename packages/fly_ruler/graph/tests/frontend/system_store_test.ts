import { assert, assertEquals } from "@std/assert";
import { createPinia, setActivePinia } from "pinia";
import { useSystemStore } from "../../src/stores/systemStore.ts";
import type {
  BlockData,
  BreadcrumbEntry,
  ConnectionEntry,
  GraphEdge,
  GraphNode,
  JacobianEntry,
  PathOption,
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

Deno.test(
  "systemStore derives sidebar connection entries aligned with canvas edges",
  () => {
    setActivePinia(createPinia());
    const store = useSystemStore();
    store.system = sampleSystem();

    const entries: ConnectionEntry[] = store.connectionEntries;
    const edges: GraphEdge[] = store.currentEdges;
    assertEquals(entries.map((entry) => entry.edgeId), ["e_0", "e_1", "e_2"]);
    // 侧栏条目与画布边的 id 必须一一对应，否则点选无法联动。
    assertEquals(
      edges.map((edge) => edge.id),
      entries.map((entry) => entry.edgeId),
    );

    const [first, second, third] = entries;
    assertEquals(first.src, "Root::u");
    assertEquals(first.dst, "Root._expr_sum::a");
    assertEquals(first.srcLabel, "system::u");
    assertEquals(first.dstLabel, "_expr_sum::a");
    assertEquals(first.source, "__in_u");
    assertEquals(first.target, "Root._expr_sum");
    assertEquals(first.srcExposed, true);
    assertEquals(first.dstExposed, false);

    assertEquals(second.source, "Root._expr_sum");
    assertEquals(second.target, "Root.plant");
    assertEquals(second.sourcePort, "y");
    assertEquals(second.targetPort, "u");
    assertEquals(second.srcExposed, false);
    assertEquals(second.dstExposed, false);

    assertEquals(third.target, "__out_y");
    assertEquals(third.dstLabel, "system::y");
    assertEquals(third.dstExposed, true);
    assertEquals(third.srcExposed, false);
  },
);

Deno.test(
  "systemStore derives Jacobian dependency entries and inspector metadata",
  () => {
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

    const entries: JacobianEntry[] = store.jacobianEntries;
    assertEquals(entries.map((entry) => entry.edgeId), ["jac_0", "jac_1"]);
    assertEquals(entries.map((entry) => entry.role), ["output", "wrt"]);
    // 虚拟边的 id 同样要和画布对得上。
    const edges: GraphEdge[] = store.currentEdges;
    assertEquals(
      edges.filter((edge) => edge.id.startsWith("jac_")).map((edge) => edge.id),
      entries.map((entry) => entry.edgeId),
    );

    assertEquals(entries[0].src, "Root.plant::y");
    assertEquals(entries[0].srcLabel, "plant::y");
    assertEquals(entries[0].dstLabel, "effectiveness::output");
    assertEquals(entries[0].target, "Root.effectiveness");
    assertEquals(entries[0].name, "effectiveness");
    assertEquals(entries[0].request.output_path, "Root.plant::y");
    // `Root.plant::u` 是连接的目标，因此求导变量要沿连接回溯到它真正的来源。
    assertEquals(entries[1].src, "Root._expr_sum::y");
    assertEquals(entries[1].srcLabel, "_expr_sum::y");
    assertEquals(entries[1].dstLabel, "effectiveness::wrt");
    assertEquals(entries[1].request.wrt_path, "Root.plant::u");

    store.selectEdge("jac_0");
    assertEquals(store.selectedKind, "jacobianEdge");
    assertEquals(store.selectedJacobian?.edgeId, "jac_0");
    assertEquals(store.selectedConnection, null);
    assertEquals(store.selectedJacobianRequest?.name, "effectiveness");
    assertEquals(store.selectedNodeId, null);

    // 选中 Jacobian 块本身时，右栏仍要能补出求导元数据。
    store.selectNode("Root.effectiveness");
    assertEquals(store.selectedKind, "block");
    assertEquals(store.selectedEdgeId, null);
    assertEquals(store.selectedJacobianRequest?.output_path, "Root.plant::y");
  },
);

Deno.test("systemStore shares one highlight set between sidebar and canvas", () => {
  setActivePinia(createPinia());
  const store = useSystemStore();
  store.system = sampleSystem();

  store.selectEdge("e_1");
  assertEquals(store.selectedKind, "connection");
  assertEquals(store.selectedConnection?.edgeId, "e_1");
  assertEquals(store.highlight.primaryEdge, "e_1");
  assertEquals(store.highlight.primaryNode, null);
  assertEquals([...store.highlight.edges], ["e_1"]);
  assertEquals(
    [...store.highlight.nodes].sort(),
    ["Root._expr_sum", "Root.plant"],
  );

  // 悬停优先于选中：划过侧栏时画布临时跟随，主高亮换成悬停节点。
  store.hoverNode("Root.plant");
  assertEquals(store.activeNodeId, "Root.plant");
  assertEquals(store.highlight.primaryNode, "Root.plant");
  assertEquals(
    [...store.highlight.edges].sort(),
    ["e_1", "e_2"],
  );
  assertEquals(
    [...store.highlight.nodes].sort(),
    ["Root._expr_sum", "Root.plant", "__out_y"],
  );

  store.clearHover();
  assertEquals(store.activeNodeId, null);
  assertEquals(store.activeEdgeId, "e_1");
  assertEquals(store.highlight.primaryNode, null);
  assertEquals(store.highlight.primaryEdge, "e_1");

  // 未选中节点时，悬停一条边会把它的两端一起纳入高亮。
  store.selectEdge(null);
  store.hoverEdge("e_2");
  assertEquals(store.activeEdgeId, "e_2");
  assertEquals(store.highlight.primaryEdge, "e_2");
  assertEquals(
    [...store.highlight.nodes].sort(),
    ["Root.plant", "__out_y"],
  );

  store.clearHover();
  assertEquals(store.activeEdgeId, null);
  assertEquals(store.highlight.primaryEdge, null);
  assertEquals(store.highlight.nodes.size, 0);
  assertEquals(store.highlight.edges.size, 0);
});

/** 根 → `Root.inner_loop` → `Root.inner_loop.inner_loop` 的嵌套夹具。 */
function nestedSystem(): SystemData {
  const inner = sampleSystem();
  inner.name = "inner_loop";
  inner.system_inputs = [portIr("Root.inner_loop::u", "u")];
  inner.system_outputs = [portIr("Root.inner_loop::y", "y")];

  const deepest = sampleSystem();
  deepest.name = "inner_loop";
  deepest.system_inputs = [portIr("Root.inner_loop.inner_loop::u", "u")];
  deepest.system_outputs = [portIr("Root.inner_loop.inner_loop::y", "y")];
  inner.subsystems = [deepest];

  const root = sampleSystem();
  root.subsystems = [inner];
  return root;
}

Deno.test(
  "systemStore ranks breadcrumb candidates by prefix, leaf name and initials",
  () => {
    setActivePinia(createPinia());
    const store = useSystemStore();
    store.system = nestedSystem();

    const options: PathOption[] = store.pathOptions;
    assertEquals(
      options.map((option) => option.path),
      ["Root.inner_loop", "Root.inner_loop.inner_loop"],
    );
    assertEquals(
      options.map((option) => option.label),
      ["Root/inner_loop", "Root/inner_loop/inner_loop"],
    );
    assertEquals(
      options.map((option) => option.depth),
      [1, 2],
    );

    // 空查询优先列出当前层（根）下的子系统。
    assertEquals(store.suggestPaths("")[0].path, "Root.inner_loop");
    // 路径前缀匹配整棵树的候选。
    assertEquals(store.suggestPaths("root.")[0].path, "Root.inner_loop");
    // 首字母缩写 `il` 命中 `inner_loop`（`inner` + `loop`）。
    const initials: PathOption[] = store.suggestPaths("il");
    assertEquals(
      initials.map((option) => option.path),
      ["Root.inner_loop", "Root.inner_loop.inner_loop"],
    );
    // 子串也能命中，但没有前缀匹配时排在后面。
    assertEquals(store.suggestPaths("loop").length, 2);
    assertEquals(store.suggestPaths("nothing"), []);
  },
);

Deno.test("systemStore jumps to a path and reports the navigation level", () => {
  setActivePinia(createPinia());
  const store = useSystemStore();
  store.system = nestedSystem();

  assert(store.jumpToPath("Root.inner_loop.inner_loop"));
  // 下钻到目标的父层，并选中目标子系统，由画布负责居中。
  assertEquals(store.pathStack, ["Root.inner_loop"]);
  assertEquals(store.selectedNodeId, "Root.inner_loop.inner_loop");
  const nested: BreadcrumbEntry[] = store.breadcrumbEntries;
  // 面包屑走的是已下钻的父层，目标子系统本身处于选中态而不是已展开态。
  assertEquals(
    nested.map((entry) => entry.name),
    ["Root", "inner_loop"],
  );
  assertEquals(
    nested.map((entry) => entry.level),
    [0, 1],
  );
  assertEquals(
    nested.map((entry) => entry.isLast),
    [false, true],
  );
  // 当前层只剩一个子系统，它必须排在空查询候选的首位。
  assertEquals(store.suggestPaths("")[0].path, "Root.inner_loop.inner_loop");

  // 也可以直接用叶子名跳转（取先序遇到的第一个同名项）。
  assert(store.jumpToPath("inner_loop"));
  assertEquals(store.pathStack, []);
  assertEquals(store.selectedNodeId, "Root.inner_loop");
  assertEquals(store.suggestPaths("")[0].path, "Root.inner_loop");

  // 跳回根系统会清空下钻路径与选中项。
  assert(store.jumpToPath("Root"));
  assertEquals(store.pathStack, []);
  assertEquals(store.selectedNodeId, null);
  const rootOnly: BreadcrumbEntry[] = store.breadcrumbEntries;
  assertEquals(
    rootOnly.map((entry) => entry.isLast),
    [true],
  );

  assertEquals(store.jumpToPath(""), false);
  assertEquals(store.jumpToPath("no_such_path"), false);
  assertEquals(store.pathStack, []);
});

Deno.test("systemStore keeps descriptions when selecting and entering subsystems", () => {
  setActivePinia(createPinia());
  const store = useSystemStore();
  const root = sampleSystem();
  root.description = "Root description\n\nSecond paragraph";
  root.blocks["Root.plant"].description = "Plant description";
  const child = sampleSystem();
  child.name = "child";
  child.description = "Child description\nSecond line";
  child.system_inputs = [portIr("Root.child::u", "u")];
  child.system_outputs = [portIr("Root.child::y", "y")];
  child.blocks = {
    "Root.child.plant": block("Root.child.plant", ["u"], ["y"]),
  };
  child.blocks["Root.child.plant"].description = "Nested plant description";
  child.connections = [];
  root.subsystems = [child];
  store.system = root;

  assertEquals(store.currentSystem?.description, root.description);
  store.selectNode("Root.plant");
  assertEquals(store.selectedBlock?.description, "Plant description");
  store.selectNode("Root.child");
  assertEquals(store.selectedSubsystem?.description, child.description);
  store.enterSubsystem("Root.child");
  assertEquals(store.currentSystem?.description, child.description);
  store.selectNode("Root.child.plant");
  assertEquals(store.selectedBlock?.description, "Nested plant description");
});
