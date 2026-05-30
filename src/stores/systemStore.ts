import { defineStore } from "pinia";
import { computed, ref } from "vue";
import { getSystem } from "@/api/client";
import type {
  BlockData,
  BlockDefinition,
  GraphEdge,
  GraphNode,
  OutputSpec,
  ParamSpec,
  PortData,
  PortKind,
  PortSpecBase,
  StateSpec,
  SystemData,
  SystemProxySpec,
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

function flattenPorts(def: BlockDefinition): PortData[] {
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

function proxyToPort(spec: SystemProxySpec, kind: PortKind): PortData {
  return {
    name: spec.name,
    kind,
    dtype: spec.dtype,
    dim: spec.dim,
    description: spec.description,
    unit: spec.unit,
  };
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
  const pathStack = ref<string[]>([]);
  const selectedNodeId = ref<string | null>(null);

  const currentSystem = computed<SystemData | null>(() => {
    if (!system.value) return null;
    let sys = system.value;
    for (const name of pathStack.value) {
      const next = sys.subsystems.find((s) => s.name === name);
      if (!next) return null;
      sys = next;
    }
    return sys;
  });

  const currentNodes = computed<GraphNode[]>(() => {
    const sys = currentSystem.value;
    if (!sys) return [];

    const nodes: GraphNode[] = [];

    for (const block of sys.blocks) {
      nodes.push({
        id: block.name,
        type: "block",
        position: { x: 0, y: 0 },
        data: {
          name: block.name,
          typeId: block.type_id,
          ports: flattenPorts(block.definition),
          config: block.config,
        },
      });
    }

    for (const sub of sys.subsystems) {
      nodes.push({
        id: sub.name,
        type: "subsystem",
        position: { x: 0, y: 0 },
        data: {
          name: sub.name,
          ports: [
            ...sub.exposed_inputs.map((p) => proxyToPort(p, "input")),
            ...sub.exposed_outputs.map((p) => proxyToPort(p, "output")),
          ],
          blockCount: sub.blocks.length,
          subsystemCount: sub.subsystems.length,
        },
      });
    }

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

    for (let i = 0; i < sys.connections.length; i++) {
      const conn = sys.connections[i];
      const src = splitPortRef(conn.src);
      const dst = splitPortRef(conn.dst);
      edges.push({
        id: `e_${i}`,
        source: src.owner,
        target: dst.owner,
        sourceHandle: src.port,
        targetHandle: dst.port,
      });
    }

    for (const exp of sys.exposed_inputs) {
      const tgt = splitPortRef(exp.target_port_path);
      edges.push({
        id: `e_in_${exp.name}`,
        source: `__in_${exp.name}`,
        target: tgt.owner,
        sourceHandle: exp.name,
        targetHandle: tgt.port,
      });
    }

    for (const exp of sys.exposed_outputs) {
      const tgt = splitPortRef(exp.target_port_path);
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

  const selectedExposedInput = computed<SystemProxySpec | null>(() => {
    const sys = currentSystem.value;
    if (!sys || !selectedNodeId.value?.startsWith("__in_")) return null;
    const name = selectedNodeId.value.slice(5);
    return sys.exposed_inputs.find((p) => p.name === name) ?? null;
  });

  const selectedExposedOutput = computed<SystemProxySpec | null>(() => {
    const sys = currentSystem.value;
    if (!sys || !selectedNodeId.value?.startsWith("__out_")) return null;
    const name = selectedNodeId.value.slice(6);
    return sys.exposed_outputs.find((p) => p.name === name) ?? null;
  });

  const selectedKind = computed<
    "block" | "subsystem" | "exposedInput" | "exposedOutput" | null
  >(() => {
    if (selectedBlock.value) return "block";
    if (selectedSubsystem.value) return "subsystem";
    if (selectedExposedInput.value) return "exposedInput";
    if (selectedExposedOutput.value) return "exposedOutput";
    return null;
  });

  const selectedItem = computed<
    BlockData | SystemData | SystemProxySpec | null
  >(() => {
    return (
      selectedBlock.value ??
      selectedSubsystem.value ??
      selectedExposedInput.value ??
      selectedExposedOutput.value
    );
  });

  const breadcrumb = computed(() => {
    if (!system.value) return [];
    return [system.value.name, ...pathStack.value];
  });

  async function loadSystem() {
    loading.value = true;
    error.value = null;
    try {
      system.value = await getSystem();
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
    system.value = null;
    pathStack.value = [];
    selectedNodeId.value = null;
    error.value = null;
  }

  return {
    system,
    loading,
    error,
    pathStack,
    selectedNodeId,
    currentSystem,
    currentNodes,
    currentEdges,
    selectedBlock,
    selectedSubsystem,
    selectedExposedInput,
    selectedExposedOutput,
    selectedKind,
    selectedItem,
    breadcrumb,
    loadSystem,
    enterSubsystem,
    navigateToLevel,
    selectNode,
    reset,
  };
});
