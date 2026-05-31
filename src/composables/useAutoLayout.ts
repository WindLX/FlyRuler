import dagre from "dagre";
import type { GraphEdge, GraphNode, PortData } from "@/types";

const NODE_WIDTH = 200;
const NODE_HEIGHT_BASE = 40;
const NODE_HEIGHT_PER_PORT = 16;

function nodeHeight(node: GraphNode): number {
  if (node.type === "exposedInput" || node.type === "exposedOutput") {
    return 36;
  }

  const portCount = node.data.ports?.length ?? 0;
  return Math.max(72, NODE_HEIGHT_BASE + portCount * NODE_HEIGHT_PER_PORT);
}

/**
 * Reorder input/output ports within each node so that their vertical order
 * matches the vertical order of the nodes they connect to.  This aligns
 * connected handles and dramatically reduces edge crossings.
 */
function reorderPorts(
  nodes: GraphNode[],
  edges: GraphEdge[],
  positions: Map<string, { y: number }>,
): void {
  // Build an adjacency index: which node-ids connect to which handles
  const inputTargets = new Map<string, Map<string, number>>(); // nodeId -> handle -> srcY
  const outputTargets = new Map<string, Map<string, number>>(); // nodeId -> handle -> dstY

  for (const edge of edges) {
    const srcPos = positions.get(edge.source);
    const dstPos = positions.get(edge.target);
    if (!srcPos || !dstPos) continue;

    if (edge.targetHandle) {
      const map = inputTargets.get(edge.target) ?? new Map();
      map.set(edge.targetHandle, srcPos.y);
      inputTargets.set(edge.target, map);
    }
    if (edge.sourceHandle) {
      const map = outputTargets.get(edge.source) ?? new Map();
      map.set(edge.sourceHandle, dstPos.y);
      outputTargets.set(edge.source, map);
    }
  }

  for (const node of nodes) {
    const ports = node.data.ports;
    if (!ports || ports.length === 0) continue;

    const inMap = inputTargets.get(node.id);
    const outMap = outputTargets.get(node.id);

    if (!inMap && !outMap) continue;

    // Sort: connected ports first (ordered by target y), then unconnected ports.
    // States / discrete_states / params stay in their original relative order.
    const connectedInputs: PortData[] = [];
    const unconnectedInputs: PortData[] = [];
    const connectedOutputs: PortData[] = [];
    const unconnectedOutputs: PortData[] = [];
    const others: PortData[] = [];

    for (const port of ports) {
      if (port.kind === "input") {
        if (inMap?.has(port.name)) connectedInputs.push(port);
        else unconnectedInputs.push(port);
      } else if (port.kind === "output") {
        if (outMap?.has(port.name)) connectedOutputs.push(port);
        else unconnectedOutputs.push(port);
      } else {
        others.push(port);
      }
    }

    connectedInputs.sort(
      (a, b) => (inMap!.get(a.name) ?? 0) - (inMap!.get(b.name) ?? 0),
    );
    connectedOutputs.sort(
      (a, b) => (outMap!.get(a.name) ?? 0) - (outMap!.get(b.name) ?? 0),
    );

    node.data.ports = [
      ...connectedInputs,
      ...unconnectedInputs,
      ...connectedOutputs,
      ...unconnectedOutputs,
      ...others,
    ];
  }
}

export function autoLayout(
  nodes: GraphNode[],
  edges: GraphEdge[],
): GraphNode[] {
  const g = new dagre.graphlib.Graph();
  g.setGraph({
    rankdir: "LR",
    nodesep: 100,
    ranksep: 100,
    marginx: 20,
    marginy: 20,
  });
  g.setDefaultEdgeLabel(() => ({}));

  for (const node of nodes) {
    g.setNode(node.id, { width: NODE_WIDTH, height: nodeHeight(node) });
  }

  for (const edge of edges) {
    g.setEdge(edge.source, edge.target);
  }

  dagre.layout(g);

  // Collect dagre-assigned positions for port reordering
  const positions = new Map<string, { y: number }>();
  for (const node of nodes) {
    const pos = g.node(node.id);
    if (pos) positions.set(node.id, { y: pos.y });
  }
  reorderPorts(nodes, edges, positions);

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
