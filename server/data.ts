import { resolve } from "@std/path";

// ─── Types matching Python serialization schema ───────────────────

export interface SystemData {
  name: string;
  blocks: BlockData[];
  subsystems: SystemData[];
  connections: ConnectionData[];
  exposed_inputs: SystemInputSpec[];
  exposed_outputs: SystemOutputSpec[];
}

export interface BlockData {
  name: string;
  type_id: string;
  config: Record<string, unknown>;
  definition: BlockDefinition;
}

export interface BlockDefinition {
  inputs: Record<string, InputSpec>;
  outputs: Record<string, OutputSpec>;
  states: Record<string, StateSpec>;
  discrete_states: Record<string, DiscreteStateSpec>;
  params: Record<string, ParamSpec>;
}

export interface PortSpecBase {
  name: string;
  dim: number[];
  dtype: "Float" | "Bool";
  description: string;
  unit: string;
}

export interface InputSpec extends PortSpecBase {}

export interface OutputSpec extends PortSpecBase {
  source: "state" | "input";
}

export interface StateSpec extends PortSpecBase {
  manifold: "Euclidean" | "SO3";
}

export interface DiscreteStateSpec extends PortSpecBase {}

export interface ParamSpec extends PortSpecBase {
  default?: unknown;
}

export interface SystemInputSpec extends PortSpecBase {}

export interface SystemOutputSpec extends PortSpecBase {}

export interface ConnectionData {
  src: string; // "owner::port_name"
  dst: string;
}

// ─── Public API ──────────────────────────────────────────────────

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
