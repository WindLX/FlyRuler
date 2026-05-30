// ─── Server response types (matches Python serializers schema) ───

export interface PortSpec {
  name: string;
  dim: number[];
  dtype: "Float" | "Bool";
  description: string;
  unit: string;
  manifold?: string | null;
  source?: "state" | "input";
  default?: unknown;
}

export interface BlockDefinition {
  inputs: Record<string, PortSpec>;
  outputs: Record<string, PortSpec>;
  states: Record<string, PortSpec>;
  discrete_states: Record<string, PortSpec>;
  params: Record<string, PortSpec>;
}

export interface BlockData {
  name: string;
  type_id: string;
  config: Record<string, unknown>;
  definition: BlockDefinition;
}

export interface ConnectionData {
  src: string; // "owner::port_name"
  dst: string;
}

export interface ExposedPortData {
  name: string;
  target: string; // "owner::port_name"
}

export interface SystemData {
  name: string;
  blocks: BlockData[];
  subsystems: SystemData[];
  connections: ConnectionData[];
  exposed_inputs: ExposedPortData[];
  exposed_outputs: ExposedPortData[];
}

// ─── Vue Flow component types (kept for frontend compatibility) ───

export type PortKind =
  | "input"
  | "output"
  | "state"
  | "discrete_state"
  | "param";

export interface PortData {
  name: string;
  kind: PortKind;
  dtype: string;
  dim: number[];
  description: string;
  unit: string;
  manifold?: string;
}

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

// ─── UI types ───

export type ThemeMode = "dark" | "light";

export interface ToastItem {
  id: string;
  title: string;
  description?: string;
  tone: "info" | "success" | "warning" | "danger";
}

export interface DialogPayload {
  kind: string;
  [key: string]: unknown;
}
