import { assert, assertEquals, assertLess } from "./testAssertions";
import { it as test } from "vitest";
import {
  autoLayout,
  estimateNodeSize,
  type NodeSizeOverrides,
} from "../../src/modelgraph/composables/useAutoLayout";
import type { GraphEdge, GraphNode, PortData } from "../../src/modelgraph/types/index";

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

test(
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

test(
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

test("autoLayout keeps expression nodes compact", () => {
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

/** 每个端口一行的真实 DOM 高度：行盒 16.5px 加 `py-0.5` 与服务端渲染取整后为 22px。 */
const PORT_ROW_HEIGHT = 22;
/** 组件真实高度模型：块标题区与主体合计 69px，子系统多渲染一行规模统计后为 89px。 */
const BLOCK_CHROME_HEIGHT = 69;
const SUBSYSTEM_CHROME_HEIGHT = 89;

function manyPorts(prefix: string, count = 10): PortData[] {
  return [
    ...Array.from(
      { length: count },
      (_, index) => port(`${prefix}_in_${index}`, "input"),
    ),
    ...Array.from(
      { length: count },
      (_, index) => port(`${prefix}_out_${index}`, "output"),
    ),
  ];
}

/** 按真实 DOM 高度模型算出的节点高度，与估算值分开维护，才能发现低估回归。 */
function realHeight(node: GraphNode): number {
  if (node.type === "subsystem") {
    return SUBSYSTEM_CHROME_HEIGHT +
      PORT_ROW_HEIGHT * (node.data.ports?.length ?? 0);
  }
  return BLOCK_CHROME_HEIGHT + PORT_ROW_HEIGHT * (node.data.ports?.length ?? 0);
}

/**
 * 断言同一 rank（同一列）内的节点不会互相遮盖。
 *
 * @param nodes 已布局的节点。
 * @param sizeOf 取节点高度的函数。
 * @returns 参与比较的同列节点组数。
 */
function sameColumnOverlaps(
  nodes: GraphNode[],
  sizeOf: (node: GraphNode) => number,
): string[] {
  const columns = new Map<number, GraphNode[]>();
  for (const node of nodes) {
    const key = Math.round(node.position.x);
    columns.set(key, [...(columns.get(key) ?? []), node]);
  }

  const failures: string[] = [];
  for (const column of columns.values()) {
    if (column.length < 2) continue;
    const boxes = column
      .map((node) => ({
        id: node.id,
        top: node.position.y,
        bottom: node.position.y + sizeOf(node),
      }))
      .sort((a, b) => a.top - b.top);
    for (let index = 1; index < boxes.length; index++) {
      if (boxes[index - 1].bottom > boxes[index].top) {
        failures.push(
          `${boxes[index - 1].id} 覆盖 ${boxes[index].id}`,
        );
      }
    }
  }
  return failures;
}

test(
  "autoLayout estimates every port row so tall same-rank blocks never overlap",
  () => {
    const nodes = [
      node("Root.alpha", "block", manyPorts("a")),
      node("Root.beta", "block", manyPorts("b")),
      node("Root.gamma", "subsystem", manyPorts("c")),
    ];

    const laidOut = autoLayout(nodes, []);

    const alpha = laidOut.find((item) => item.id === "Root.alpha");
    const gamma = laidOut.find((item) => item.id === "Root.gamma");
    assert(alpha);
    assert(gamma);

    // 端口行模型必须被钉住：块 58 + 22N，子系统 78 + 22N。
    assertEquals(
      estimateNodeSize(alpha).height,
      58 + PORT_ROW_HEIGHT * 20,
    );
    assertEquals(
      estimateNodeSize(gamma).height,
      78 + PORT_ROW_HEIGHT * 20,
    );

    // 夹具必须真的产生同列节点，检查才有意义。
    const columns = new Set(laidOut.map((item) => Math.round(item.position.x)));
    assertLess(columns.size, laidOut.length);

    assertEquals(sameColumnOverlaps(laidOut, realHeight), []);
  },
);

test(
  "autoLayout honors measured node sizes and keeps measured boxes apart",
  () => {
    const nodes = [
      node("Root.alpha", "block", manyPorts("a")),
      node("Root.beta", "block", manyPorts("b")),
    ];
    const measuredHeight = realHeight(nodes[0]);
    const overrides: NodeSizeOverrides = {
      "Root.alpha": { height: measuredHeight },
      "Root.beta": { height: measuredHeight },
    };

    const laidOut = autoLayout(nodes, [], overrides);
    const sorted = [...laidOut].sort((a, b) => a.position.y - b.position.y);

    assertEquals(sorted.length, 2);
    // dagre 同 rank 间距是 nodesep，这里必须按测量高度而非估算高度留白。
    assertEquals(
      Math.round(sorted[1].position.y - sorted[0].position.y),
      measuredHeight + 90,
    );
    assertEquals(sameColumnOverlaps(laidOut, realHeight), []);
  },
);
