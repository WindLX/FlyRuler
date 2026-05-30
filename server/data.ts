import { join, resolve } from "@std/path";

// ─── Types mirroring Python schema ───────────────────────────────

interface PortRef {
  path: string;
}

interface PortData {
  name: string;
  kind: "input" | "output" | "state" | "discrete_state" | "param";
  dtype: string;
  dim: number[];
  description: string;
  unit: string;
  manifold?: string;
}

interface ExposedPortData {
  name: string;
  target: PortRef;
}

interface BlockData {
  name: string;
  type_id: string;
  config: Record<string, unknown>;
  ports: PortData[];
  ui_data: Record<string, unknown>;
}

interface ConnectionData {
  src: PortRef;
  dst: PortRef;
}

interface SystemData {
  name: string;
  subsystems: SystemData[];
  blocks: BlockData[];
  connections: ConnectionData[];
  exposed_inputs: ExposedPortData[];
  exposed_outputs: ExposedPortData[];
  ui_data: Record<string, unknown>;
}

// ─── Vue Flow types ──────────────────────────────────────────────

export interface GraphNode {
  id: string;
  type: "block" | "subsystem" | "exposedInput" | "exposedOutput";
  position: { x: number; y: number };
  data: {
    name: string;
    typeId?: string;
    ports: PortData[];
    config?: Record<string, unknown>;
    blockCount?: number;
    subsystemCount?: number;
  };
}

export interface GraphEdge {
  id: string;
  source: string;
  target: string;
  sourceHandle?: string;
  targetHandle?: string;
}

export interface SystemGraph {
  nodes: GraphNode[];
  edges: GraphEdge[];
  name: string;
  raw: SystemData;
}

// ─── Layout constants ────────────────────────────────────────────

const NODE_WIDTH = 180;
const NODE_HEIGHT_BASE = 40;
const NODE_HEIGHT_PER_PORT = 20;
const NODE_GAP_X = 60;
const NODE_GAP_Y = 40;
const SUBSYSTEM_PADDING = 20;

// ─── Public API ──────────────────────────────────────────────────

export async function createSystemAccess(dataDir: string) {
  const resolvedDataDir = resolve(dataDir);

  return {
    dataDir: resolvedDataDir,
    getSystemGraph: () => loadSystemGraph(resolvedDataDir),
    getRawSystem: () => loadRawSystem(resolvedDataDir),
    async close() {
      // no-op for now
    },
  };
}

// ─── File loading ────────────────────────────────────────────────

async function findSystemJson(dataDir: string): Promise<string | null> {
  try {
    for await (const entry of Deno.readDir(dataDir)) {
      if (entry.isFile && entry.name.endsWith(".json")) {
        return join(dataDir, entry.name);
      }
    }
  } catch {
    // directory may not exist
  }
  return null;
}

async function loadRawSystem(dataDir: string): Promise<SystemData | null> {
  const filePath = await findSystemJson(dataDir);
  if (!filePath) return null;
  const content = await Deno.readTextFile(filePath);
  return JSON.parse(content) as SystemData;
}

async function loadSystemGraph(dataDir: string): Promise<SystemGraph | null> {
  const raw = await loadRawSystem(dataDir);
  if (!raw) return null;
  return toVueFlow(raw);
}

// ─── Vue Flow conversion ─────────────────────────────────────────

function toVueFlow(system: SystemData): SystemGraph {
  const nodes: GraphNode[] = [];
  const edges: GraphEdge[] = [];

  // 1. Create nodes for blocks
  for (const block of system.blocks ?? []) {
    const ui = block.ui_data as Record<string, number>;
    const pos =
      ui?.x !== undefined && ui?.y !== undefined ? { x: ui.x, y: ui.y } : null;

    nodes.push({
      id: block.name,
      type: "block",
      position: pos ?? { x: 0, y: 0 },
      data: {
        name: block.name,
        typeId: block.type_id,
        ports: block.ports,
        config: block.config,
      },
    });
  }

  // 2. Create nodes for subsystems
  for (const sub of system.subsystems ?? []) {
    const ui = sub.ui_data as Record<string, number>;
    const pos =
      ui?.x !== undefined && ui?.y !== undefined ? { x: ui.x, y: ui.y } : null;

    nodes.push({
      id: sub.name,
      type: "subsystem",
      position: pos ?? { x: 0, y: 0 },
      data: {
        name: sub.name,
        ports: [],
        blockCount: (sub.blocks ?? []).length,
        subsystemCount: (sub.subsystems ?? []).length,
      },
    });
  }

  // 3. Create exposed input nodes (virtual boundary nodes)
  for (const exp of system.exposed_inputs ?? []) {
    nodes.push({
      id: `__in_${exp.name}`,
      type: "exposedInput",
      position: { x: 0, y: 0 },
      data: {
        name: exp.name,
        ports: [
          {
            name: exp.name,
            kind: "output",
            dtype: "f64",
            dim: [],
            description: "",
            unit: "",
          },
        ],
      },
    });
  }

  // 4. Create exposed output nodes (virtual boundary nodes)
  for (const exp of system.exposed_outputs ?? []) {
    nodes.push({
      id: `__out_${exp.name}`,
      type: "exposedOutput",
      position: { x: 0, y: 0 },
      data: {
        name: exp.name,
        ports: [
          {
            name: exp.name,
            kind: "input",
            dtype: "f64",
            dim: [],
            description: "",
            unit: "",
          },
        ],
      },
    });
  }

  // 5. Create edges from connections
  for (const conn of system.connections ?? []) {
    const { owner: srcOwner, port: srcPort } = splitPortRef(conn.src.path);
    const { owner: dstOwner, port: dstPort } = splitPortRef(conn.dst.path);

    edges.push({
      id: `e_${conn.src.path}_${conn.dst.path}`,
      source: srcOwner,
      target: dstOwner,
      sourceHandle: srcPort,
      targetHandle: dstPort,
    });
  }

  // 6. Create edges from exposed inputs
  for (const exp of system.exposed_inputs ?? []) {
    const { owner, port } = splitPortRef(exp.target.path);
    edges.push({
      id: `e_in_${exp.name}_${exp.target.path}`,
      source: `__in_${exp.name}`,
      target: owner,
      sourceHandle: exp.name,
      targetHandle: port,
    });
  }

  // 7. Create edges from exposed outputs
  for (const exp of system.exposed_outputs ?? []) {
    const { owner, port } = splitPortRef(exp.target.path);
    edges.push({
      id: `e_out_${exp.target.path}_${exp.name}`,
      source: owner,
      target: `__out_${exp.name}`,
      sourceHandle: port,
      targetHandle: exp.name,
    });
  }

  // 8. Auto-layout for nodes without position
  autoLayout(nodes, edges);

  return { nodes, edges, name: system.name, raw: system };
}

function splitPortRef(path: string): { owner: string; port: string } {
  const idx = path.lastIndexOf("::");
  if (idx < 0) {
    return { owner: path, port: "" };
  }
  return {
    owner: path.slice(0, idx),
    port: path.slice(idx + 2),
  };
}

// ─── Auto-layout (layered) ───────────────────────────────────────

function autoLayout(nodes: GraphNode[], edges: GraphEdge[]) {
  // Separate positioned and unpositioned nodes
  const positioned = nodes.filter(
    (n) => n.position.x !== 0 || n.position.y !== 0,
  );
  const unpositioned = nodes.filter(
    (n) => n.position.x === 0 && n.position.y === 0,
  );

  if (unpositioned.length === 0) return;

  // Build adjacency for unpositioned nodes
  const nodeIds = new Set(unpositioned.map((n) => n.id));
  const inDegree = new Map<string, number>();
  const outEdges = new Map<string, string[]>();

  for (const node of unpositioned) {
    inDegree.set(node.id, 0);
    outEdges.set(node.id, []);
  }

  for (const edge of edges) {
    if (nodeIds.has(edge.source) && nodeIds.has(edge.target)) {
      const degree = inDegree.get(edge.target) ?? 0;
      inDegree.set(edge.target, degree + 1);
      const outs = outEdges.get(edge.source) ?? [];
      outs.push(edge.target);
      outEdges.set(edge.source, outs);
    }
  }

  // Topological sort layers
  const layers: string[][] = [];
  const queue = unpositioned
    .filter((n) => (inDegree.get(n.id) ?? 0) === 0)
    .map((n) => n.id);

  const visited = new Set<string>();

  while (queue.length > 0) {
    const layerSize = queue.length;
    const layer: string[] = [];

    for (let i = 0; i < layerSize; i++) {
      const id = queue.shift()!;
      if (visited.has(id)) continue;
      visited.add(id);
      layer.push(id);

      for (const next of outEdges.get(id) ?? []) {
        const deg = (inDegree.get(next) ?? 0) - 1;
        inDegree.set(next, deg);
        if (deg === 0) {
          queue.push(next);
        }
      }
    }

    if (layer.length > 0) {
      layers.push(layer);
    }
  }

  // Handle cycles (any remaining unvisited nodes)
  for (const node of unpositioned) {
    if (!visited.has(node.id)) {
      const lastLayer = layers.at(-1);
      if (lastLayer) {
        lastLayer.push(node.id);
      } else {
        layers.push([node.id]);
      }
    }
  }

  // Assign positions
  for (let layerIdx = 0; layerIdx < layers.length; layerIdx++) {
    const layer = layers[layerIdx];
    const x = layerIdx * (NODE_WIDTH + NODE_GAP_X) + 50;

    for (let nodeIdx = 0; nodeIdx < layer.length; nodeIdx++) {
      const node = unpositioned.find((n) => n.id === layer[nodeIdx]);
      if (!node) continue;

      const portCount = node.data.ports?.length ?? 0;
      const height = NODE_HEIGHT_BASE + portCount * NODE_HEIGHT_PER_PORT;

      const y = nodeIdx * (height + NODE_GAP_Y) + 50;
      node.position = { x, y };
    }
  }

  // Position exposed inputs on the far left, outputs on the far right
  const maxLayerX =
    layers.length > 0
      ? (layers.length - 1) * (NODE_WIDTH + NODE_GAP_X) + 50
      : 200;

  for (const node of unpositioned) {
    if (node.type === "exposedInput") {
      node.position = { x: 0, y: node.position.y };
    } else if (node.type === "exposedOutput") {
      node.position = {
        x: maxLayerX + NODE_WIDTH + NODE_GAP_X,
        y: node.position.y,
      };
    }
  }
}
