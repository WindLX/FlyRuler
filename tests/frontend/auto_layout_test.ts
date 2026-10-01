import { assert, assertEquals, assertLess } from "@std/assert";
import { autoLayout } from "../../src/composables/useAutoLayout.ts";
import type { GraphEdge, GraphNode, PortData } from "../../src/types/index.ts";

function port(name: string, kind: PortData["kind"]): PortData {
  return {
    name,
    kind,
    dtype: "Float",
    dim: [1],
    description: "",
    unit: "",
  };
}

function node(
  id: string,
  type: GraphNode["type"],
  ports: PortData[],
): GraphNode {
  return {
    id,
    type,
    position: { x: 0, y: 0 },
    data: {
      name: id,
      path: id,
      typeId: type === "block" ? "test" : undefined,
      ports,
      semanticKind: type === "expression"
        ? "expr"
        : type === "exposedInput"
        ? "exposedInput"
        : type === "exposedOutput"
        ? "exposedOutput"
        : type === "subsystem"
        ? "subsystem"
        : "block",
    },
  };
}

Deno.test(
  "autoLayout pins exposed inputs and outputs around semantic nodes",
  () => {
    const nodes = [
      node("__in_u", "exposedInput", [port("u", "output")]),
      node("__in_d", "exposedInput", [port("d", "output")]),
      node("Root.plant", "block", [
        port("u", "input"),
        port("d", "input"),
        port("y", "output"),
      ]),
      node("Root.sensor", "block", [port("y", "input"), port("out", "output")]),
      node("__out_y", "exposedOutput", [port("y", "input")]),
      node("__out_clean_y", "exposedOutput", [port("clean_y", "input")]),
    ];
    const edges: GraphEdge[] = [
      {
        id: "e0",
        source: "__in_u",
        target: "Root.plant",
        sourceHandle: "u",
        targetHandle: "u",
      },
      {
        id: "e1",
        source: "__in_d",
        target: "Root.plant",
        sourceHandle: "d",
        targetHandle: "d",
      },
      {
        id: "e2",
        source: "Root.plant",
        target: "Root.sensor",
        sourceHandle: "y",
        targetHandle: "y",
      },
      {
        id: "e3",
        source: "Root.sensor",
        target: "__out_y",
        sourceHandle: "out",
        targetHandle: "y",
      },
      {
        id: "e4",
        source: "Root.plant",
        target: "__out_clean_y",
        sourceHandle: "y",
        targetHandle: "clean_y",
      },
    ];

    const laidOut = autoLayout(nodes, edges);
    const inputs = laidOut.filter((item) => item.type === "exposedInput");
    const outputs = laidOut.filter((item) => item.type === "exposedOutput");
    const semantic = laidOut.filter(
      (item) => item.type !== "exposedInput" && item.type !== "exposedOutput",
    );

    assert(inputs.length > 0);
    assert(outputs.length > 0);
    assert(semantic.length > 0);

    const leftmostSemanticX = Math.min(
      ...semantic.map((item) => item.position.x),
    );
    const rightmostSemanticX = Math.max(
      ...semantic.map((item) => item.position.x),
    );

    for (const input of inputs) {
      assertLess(input.position.x, leftmostSemanticX);
    }
    for (const output of outputs) {
      assertLess(rightmostSemanticX, output.position.x);
    }

    const inputYs = inputs.map((item) => item.position.y).sort((a, b) => a - b);
    const outputYs = outputs
      .map((item) => item.position.y)
      .sort((a, b) => a - b);
    assertLess(inputYs[1] - inputYs[0], 50);
    assertLess(outputYs[1] - outputYs[0], 50);
  },
);

Deno.test(
  "autoLayout returns cloned nodes and preserves source node port order",
  () => {
    const sourcePorts = [
      port("late", "input"),
      port("early", "input"),
      port("out", "output"),
    ];
    const nodes = [
      node("__in_early", "exposedInput", [port("early", "output")]),
      node("__in_late", "exposedInput", [port("late", "output")]),
      node("Root.block", "block", sourcePorts),
    ];
    const edges: GraphEdge[] = [
      {
        id: "e0",
        source: "__in_early",
        target: "Root.block",
        sourceHandle: "early",
        targetHandle: "early",
      },
      {
        id: "e1",
        source: "__in_late",
        target: "Root.block",
        sourceHandle: "late",
        targetHandle: "late",
      },
    ];

    const laidOut = autoLayout(nodes, edges);
    const laidOutBlock = laidOut.find((item) => item.id === "Root.block");

    assert(laidOutBlock);
    assert(laidOutBlock !== nodes[2]);
    assertEquals(
      nodes[2].data.ports.map((item) => item.name),
      ["late", "early", "out"],
    );
  },
);

Deno.test("autoLayout keeps expression nodes compact", () => {
  const nodes = [
    node("__in_u", "exposedInput", [port("u", "output")]),
    node("Root._expr_sum", "expression", [
      port("a", "input"),
      port("b", "input"),
      port("y", "output"),
    ]),
    node("Root.plant", "block", [port("u", "input"), port("y", "output")]),
    node("__out_y", "exposedOutput", [port("y", "input")]),
  ];
  const edges: GraphEdge[] = [
    {
      id: "e0",
      source: "__in_u",
      target: "Root._expr_sum",
      sourceHandle: "u",
      targetHandle: "a",
    },
    {
      id: "e1",
      source: "Root._expr_sum",
      target: "Root.plant",
      sourceHandle: "y",
      targetHandle: "u",
    },
    {
      id: "e2",
      source: "Root.plant",
      target: "__out_y",
      sourceHandle: "y",
      targetHandle: "y",
    },
  ];

  const laidOut = autoLayout(nodes, edges);
  const expression = laidOut.find((item) => item.id === "Root._expr_sum");
  const block = laidOut.find((item) => item.id === "Root.plant");

  assert(expression);
  assert(block);
  assertLess(expression.position.x, block.position.x);
});
