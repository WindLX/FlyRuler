import { defineStore } from "pinia";
import { computed, ref } from "vue";
import { getSystemGraph } from "@/api/client";
import type {
  BlockData,
  GraphEdge,
  GraphNode,
  SystemData,
  SystemGraph,
} from "@/types";

export const useSystemStore = defineStore("system", () => {
  const graph = ref<SystemGraph | null>(null);
  const loading = ref(false);
  const error = ref<string | null>(null);
  const pathStack = ref<string[]>([]);
  const selectedNodeId = ref<string | null>(null);

  // Drill down into current system path
  const currentSystem = computed<SystemData | null>(() => {
    if (!graph.value) return null;
    let sys = graph.value.raw;
    for (const name of pathStack.value) {
      const next = sys.subsystems.find((s) => s.name === name);
      if (!next) return null;
      sys = next;
    }
    return sys;
  });

  const currentNodes = computed<GraphNode[]>(() => {
    const sys = currentSystem.value;
    if (!sys || !graph.value) return [];

    const nodes: GraphNode[] = [];

    // Blocks
    for (const block of sys.blocks) {
      const ui = block.ui_data as Record<string, number>;
      const pos =
        ui?.x !== undefined && ui?.y !== undefined
          ? { x: ui.x, y: ui.y }
          : { x: 0, y: 0 };
      nodes.push({
        id: block.name,
        type: "block",
        position: pos,
        data: {
          name: block.name,
          typeId: block.type_id,
          ports: block.ports,
          config: block.config,
        },
      });
    }

    // Subsystems
    for (const sub of sys.subsystems) {
      const ui = sub.ui_data as Record<string, number>;
      const pos =
        ui?.x !== undefined && ui?.y !== undefined
          ? { x: ui.x, y: ui.y }
          : { x: 0, y: 0 };
      nodes.push({
        id: sub.name,
        type: "subsystem",
        position: pos,
        data: {
          name: sub.name,
          ports: [],
          blockCount: sub.blocks.length,
          subsystemCount: sub.subsystems.length,
        },
      });
    }

    // Exposed inputs
    for (const exp of sys.exposed_inputs) {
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

    // Exposed outputs
    for (const exp of sys.exposed_outputs) {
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

    return nodes;
  });

  const currentEdges = computed<GraphEdge[]>(() => {
    const sys = currentSystem.value;
    if (!sys) return [];

    const edges: GraphEdge[] = [];

    for (const conn of sys.connections) {
      const src = splitPortRef(conn.src.path);
      const dst = splitPortRef(conn.dst.path);
      edges.push({
        id: `e_${conn.src.path}_${conn.dst.path}`,
        source: src.owner,
        target: dst.owner,
        sourceHandle: src.port,
        targetHandle: dst.port,
      });
    }

    for (const exp of sys.exposed_inputs) {
      const tgt = splitPortRef(exp.target.path);
      edges.push({
        id: `e_in_${exp.name}`,
        source: `__in_${exp.name}`,
        target: tgt.owner,
        sourceHandle: exp.name,
        targetHandle: tgt.port,
      });
    }

    for (const exp of sys.exposed_outputs) {
      const tgt = splitPortRef(exp.target.path);
      edges.push({
        id: `e_out_${exp.name}`,
        source: tgt.owner,
        target: `__out_${exp.name}`,
        sourceHandle: tgt.port,
        targetHandle: exp.name,
      });
    }

    return edges;
  });

  const selectedBlock = computed<BlockData | null>(() => {
    const sys = currentSystem.value;
    if (!sys || !selectedNodeId.value) return null;
    return sys.blocks.find((b) => b.name === selectedNodeId.value) ?? null;
  });

  const selectedSubsystem = computed<SystemData | null>(() => {
    const sys = currentSystem.value;
    if (!sys || !selectedNodeId.value) return null;
    return sys.subsystems.find((s) => s.name === selectedNodeId.value) ?? null;
  });

  const breadcrumb = computed(() => {
    if (!graph.value) return [];
    return [graph.value.raw.name, ...pathStack.value];
  });

  async function loadSystem() {
    loading.value = true;
    error.value = null;
    try {
      graph.value = await getSystemGraph();
      pathStack.value = [];
      selectedNodeId.value = null;
    } catch (cause) {
      error.value =
        cause instanceof Error ? cause.message : "Failed to load system";
      throw cause;
    } finally {
      loading.value = false;
    }
  }

  function enterSubsystem(name: string) {
    pathStack.value = [...pathStack.value, name];
    selectedNodeId.value = null;
  }

  function navigateToLevel(level: number) {
    pathStack.value = pathStack.value.slice(0, level);
    selectedNodeId.value = null;
  }

  function selectNode(id: string | null) {
    selectedNodeId.value = id;
  }

  function reset() {
    graph.value = null;
    pathStack.value = [];
    selectedNodeId.value = null;
    error.value = null;
  }

  return {
    graph,
    loading,
    error,
    pathStack,
    selectedNodeId,
    currentSystem,
    currentNodes,
    currentEdges,
    selectedBlock,
    selectedSubsystem,
    breadcrumb,
    loadSystem,
    enterSubsystem,
    navigateToLevel,
    selectNode,
    reset,
  };
});

function splitPortRef(path: string): { owner: string; port: string } {
  const idx = path.lastIndexOf("::");
  if (idx < 0) return { owner: path, port: "" };
  return { owner: path.slice(0, idx), port: path.slice(idx + 2) };
}
