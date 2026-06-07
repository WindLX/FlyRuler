import { defineStore } from "pinia";
import { computed, ref } from "vue";
import { getSystem } from "@/api/client";
import type {
  BlockData,
  BlockInterface,
  GraphEdge,
  GraphNode,
  OutputSpec,
  ParamSpec,
  PortData,
  PortKind,
  PortSpecBase,
  StateSpec,
  SystemData,
  SystemInputSpec,
  SystemOutputSpec,
} from "@/types";

function specToPort(spec: PortSpecBase, kind: PortKind): PortData {
  return {
    name: spec.name,
    kind,
    dtype: spec.dtype,
    dim: spec.dim,
    description: spec.description,
    unit: spec.unit,
    manifold: (spec as StateSpec).manifold ?? undefined,
    source: (spec as OutputSpec).source,
    default: (spec as ParamSpec).default,
  };
}

function flattenPorts(def: BlockInterface): PortData[] {
  const ports: PortData[] = [];
  for (const s of Object.values(def.inputs ?? {}))
    ports.push(specToPort(s, "input"));
  for (const s of Object.values(def.outputs ?? {}))
    ports.push(specToPort(s, "output"));
  for (const s of Object.values(def.states ?? {}))
    ports.push(specToPort(s, "state"));
  for (const s of Object.values(def.discrete_states ?? {}))
    ports.push(specToPort(s, "discrete_state"));
  for (const s of Object.values(def.params ?? {}))
    ports.push(specToPort(s, "param"));
  return ports;
}

function splitPortRef(path: string): { owner: string; port: string } {
  const idx = path.lastIndexOf("::");
  if (idx < 0) return { owner: path, port: "" };
  return { owner: path.slice(0, idx), port: path.slice(idx + 2) };
}

export const useSystemStore = defineStore("system", () => {
  const system = ref<SystemData | null>(null);
  const loading = ref(false);
  const error = ref<string | null>(null);
  const selectedNodeId = ref<string | null>(null);

  // No nested subsystems in new schema — currentSystem is always the root.
  const currentSystem = computed<SystemData | null>(() => system.value);

  const currentNodes = computed<GraphNode[]>(() => {
    const sys = currentSystem.value;
    if (!sys) return [];

    const nodes: GraphNode[] = [];

    for (const [path, block] of Object.entries(sys.blocks)) {
      nodes.push({
        id: path,
        type: "block",
        position: { x: 0, y: 0 },
        data: {
          name: path,
          typeId: block.type_id,
          ports: flattenPorts(block.interface),
          config: block.config,
        },
      });
    }

    for (const exp of sys.system_inputs) {
      nodes.push({
        id: `__in_${exp.name}`,
        type: "exposedInput",
        position: { x: 0, y: 0 },
        data: {
          name: exp.name,
          ports: [
            {
              name: exp.name,
              kind: "output" as PortKind,
              dtype: exp.dtype,
              dim: exp.dim,
              description: exp.description,
              unit: exp.unit,
            },
          ],
        },
      });
    }

    for (const exp of sys.system_outputs) {
      nodes.push({
        id: `__out_${exp.name}`,
        type: "exposedOutput",
        position: { x: 0, y: 0 },
        data: {
          name: exp.name,
          ports: [
            {
              name: exp.name,
              kind: "input" as PortKind,
              dtype: exp.dtype,
              dim: exp.dim,
              description: exp.description,
              unit: exp.unit,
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

    // Merge explicit + implicit connections
    const allConnections = [
      ...sys.connections,
      ...(sys.implicit_connections || []),
    ];
    for (let i = 0; i < allConnections.length; i++) {
      const conn = allConnections[i];
      const src = splitPortRef(conn.src);
      const dst = splitPortRef(conn.dst);
      const srcIsSystemInput =
        src.owner === "Root" && sys.system_inputs.some((p) => p.name === src.port);
      const dstIsSystemOutput =
        dst.owner === "Root" && sys.system_outputs.some((p) => p.name === dst.port);
      edges.push({
        id: `e_${i}`,
        source: srcIsSystemInput ? `__in_${src.port}` : src.owner,
        target: dstIsSystemOutput ? `__out_${dst.port}` : dst.owner,
        sourceHandle: src.port,
        targetHandle: dst.port,
      });
    }

    return edges;
  });

  const selectedBlock = computed<BlockData | null>(() => {
    const sys = currentSystem.value;
    if (!sys || !selectedNodeId.value) return null;
    const block = sys.blocks[selectedNodeId.value];
    return block ? { ...block, name: selectedNodeId.value } : null;
  });

  const selectedExposedInput = computed<SystemInputSpec | null>(() => {
    const sys = currentSystem.value;
    if (!sys || !selectedNodeId.value?.startsWith("__in_")) return null;
    const name = selectedNodeId.value.slice(5);
    return sys.system_inputs.find((p) => p.name === name) ?? null;
  });

  const selectedExposedOutput = computed<SystemOutputSpec | null>(() => {
    const sys = currentSystem.value;
    if (!sys || !selectedNodeId.value?.startsWith("__out_")) return null;
    const name = selectedNodeId.value.slice(6);
    return sys.system_outputs.find((p) => p.name === name) ?? null;
  });

  const pathStack = ref<string[]>([]);
  const breadcrumb = computed(() => [system.value?.name ?? "System"]);
  const selectedSubsystem = computed<SystemData | null>(() => null);

  const selectedKind = computed<
    "block" | "exposedInput" | "exposedOutput" | null
  >(() => {
    if (selectedBlock.value) return "block";
    if (selectedExposedInput.value) return "exposedInput";
    if (selectedExposedOutput.value) return "exposedOutput";
    return null;
  });

  const selectedItem = computed<
    BlockData | SystemInputSpec | SystemOutputSpec | null
  >(() => {
    return (
      selectedBlock.value ??
      selectedExposedInput.value ??
      selectedExposedOutput.value
    );
  });

  async function loadSystem() {
    loading.value = true;
    error.value = null;
    try {
      system.value = await getSystem();
      selectedNodeId.value = null;
    } catch (cause) {
      error.value =
        cause instanceof Error ? cause.message : "Failed to load system";
      throw cause;
    } finally {
      loading.value = false;
    }
  }

  function selectNode(id: string | null) {
    selectedNodeId.value = id;
  }

  function reset() {
    system.value = null;
    selectedNodeId.value = null;
    error.value = null;
  }

  return {
    system,
    loading,
    error,
    selectedNodeId,
    currentSystem,
    currentNodes,
    currentEdges,
    selectedBlock,
    selectedExposedInput,
    selectedExposedOutput,
    selectedKind,
    selectedItem,
    pathStack,
    breadcrumb,
    selectedSubsystem,
    enterSubsystem: (_name: string) => {},
    navigateToLevel: (_level: number) => {},
    loadSystem,
    selectNode,
    reset,
  };
});
