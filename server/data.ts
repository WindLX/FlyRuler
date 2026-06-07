import { resolve } from "@std/path";

export interface SystemData {
  schema: "fly-ruler.system-ir";
  name: string;
  blocks: Record<string, BlockData>;
  connections: ConnectionData[];
  implicit_connections: ConnectionData[];
  system_inputs: PortMeta[];
  system_outputs: PortMeta[];
  resources: Record<string, ResourceMeta>;
}

export interface BlockData {
  key: string;
  type_id: string;
  config: Record<string, unknown>;
  interface: BlockInterfaceData;
  outputs: Record<string, unknown>;
  dynamics: Record<string, unknown>;
  next_step: Record<string, unknown>;
  constraints: Record<string, unknown>;
  effects: Record<string, unknown>;
}

export interface BlockInterfaceData {
  inputs: Record<string, PortSpec>;
  outputs: Record<string, PortSpec & { source: "state" | "input" }>;
  states: Record<string, PortSpec & { manifold: "Euclidean" | "SO3" }>;
  discrete_states: Record<string, PortSpec>;
  params: Record<string, PortSpec & { default?: unknown }>;
}

export interface PortSpec {
  name: string;
  dim: number[];
  dtype: "Float" | "Bool";
  description: string;
  unit: string;
}

export interface PortMeta extends PortSpec {
  path: string;
  expr?: unknown;
}

export interface ResourceMeta {
  path: string;
  name: string;
  kind: string;
  data: Record<string, unknown>;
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
