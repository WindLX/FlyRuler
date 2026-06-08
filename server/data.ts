import { resolve } from "@std/path";

export interface SystemData {
  schema: "fly-ruler.system-ir";
  name: string;
  blocks: Record<string, BlockData>;
  connections: ConnectionData[];
  system_inputs: PortIr[];
  system_outputs: PortIr[];
  resources: Record<string, ResourceMeta>;
  subsystems: SystemData[];
}

export interface BlockData {
  key: string;
  type_id: string;
  config: Record<string, unknown>;
  inputs: Record<string, PortDecl>;
  outputs: Record<string, PortDecl>;
  states: Record<string, PortDecl>;
  discrete_states: Record<string, PortDecl>;
  params: Record<string, PortDecl>;
  output_exprs: Record<string, unknown>;
  dynamics: Record<string, unknown>;
  next_step: Record<string, unknown>;
  constraints: Record<string, unknown>;
  effects: Record<string, unknown>;
}

export interface PortDecl {
  name: string;
  path: string;
  dim: number[];
  dtype: "Float" | "Bool";
  kind: "input" | "output" | "state" | "discrete_state" | "param";
  description: string;
  unit: string;
  manifold?: "Euclidean" | "SO3";
  default_value?: unknown;
}

export interface PortIr {
  name: string;
  path: string;
  dim: number[];
  dtype: "Float" | "Bool";
  description: string;
  unit: string;
  signal_kind?: "system_input" | "system_output";
  default_value?: unknown;
  manifold?: "Euclidean" | "SO3";
  expr?: unknown;
}

export interface ResourceMeta {
  path: string;
  name: string;
  kind: string;
  input_dims: number[][];
  output_dim: number[] | null;
  value_shape: number[] | null;
  grid_shape: number[] | null;
  method: string;
}

export interface ConnectionData {
  src: string;
  dst: string;
}

export function createSystemAccess(filePath: string) {
  const resolvedPath = resolve(filePath);

  return {
    filePath: resolvedPath,
    getSystem: () => loadSystem(resolvedPath),
    async close() {
      // no-op
    },
  };
}

async function loadSystem(filePath: string): Promise<SystemData> {
  const content = await Deno.readTextFile(filePath);
  return JSON.parse(content) as SystemData;
}
