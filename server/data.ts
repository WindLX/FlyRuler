import { resolve } from "@std/path";

// ─── Types matching Python serialization schema ───────────────────

export interface SystemData {
  name: string;
  blocks: BlockData[];
  subsystems: SystemData[];
  connections: ConnectionData[];
  exposed_inputs: ExposedPortData[];
  exposed_outputs: ExposedPortData[];
}

export interface BlockData {
  name: string;
  type_id: string;
  config: Record<string, unknown>;
  definition: BlockDefinition;
}

export interface BlockDefinition {
  inputs: Record<string, PortSpec>;
  outputs: Record<string, PortSpec>;
  states: Record<string, PortSpec>;
  discrete_states: Record<string, PortSpec>;
  params: Record<string, ParamSpec>;
}

export interface PortSpec {
  name: string;
  dim: number[];
  dtype: "Float" | "Bool";
  description: string;
  unit: string;
  manifold?: string | null;
  source?: "state" | "input";
}

export interface ParamSpec extends PortSpec {
  default?: unknown;
}

export interface ConnectionData {
  src: string; // "owner::port_name"
  dst: string;
}

export interface ExposedPortData {
  name: string;
  target: string; // "owner::port_name"
}

// ─── Public API ──────────────────────────────────────────────────

export async function createSystemAccess(filePath: string) {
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
