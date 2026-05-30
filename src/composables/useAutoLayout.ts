import dagre from "dagre";
import type { GraphEdge, GraphNode } from "@/types";

const NODE_WIDTH = 200;
const NODE_HEIGHT_BASE = 60;
const NODE_HEIGHT_PER_PORT = 18;

function nodeHeight(node: GraphNode): number {
  if (node.type === "exposedInput" || node.type === "exposedOutput") {
    return 36;
  }

  const portCount = node.data.ports?.length ?? 0;
  return Math.max(72, NODE_HEIGHT_BASE + portCount * NODE_HEIGHT_PER_PORT);
}

export function autoLayout(
  nodes: GraphNode[],
  edges: GraphEdge[],
): GraphNode[] {
  const g = new dagre.graphlib.Graph();
  g.setGraph({
    rankdir: "LR",
    nodesep: 80,
    ranksep: 120,
    marginx: 40,
    marginy: 40,
  });
  g.setDefaultEdgeLabel(() => ({}));

  for (const node of nodes) {
    g.setNode(node.id, { width: NODE_WIDTH, height: nodeHeight(node) });
  }

  for (const edge of edges) {
    g.setEdge(edge.source, edge.target);
  }

  dagre.layout(g);

  return nodes.map((node) => {
    const pos = g.node(node.id);
    if (!pos) return node;
    return {
      ...node,
      position: {
        x: pos.x - NODE_WIDTH / 2,
        y: pos.y - nodeHeight(node) / 2,
      },
    };
  });
}
