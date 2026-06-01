// ─── Server response types (matches Python serializers schema) ───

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

export interface BlockDefinition {
  inputs: Record<string, InputSpec>;
  outputs: Record<string, OutputSpec>;
  states: Record<string, StateSpec>;
  discrete_states: Record<string, DiscreteStateSpec>;
  params: Record<string, ParamSpec>;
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

export interface InterfaceAlias {
  name: string;
  port_paths: string[];
}

export interface SystemData {
  name: string;
  blocks: BlockData[];
  subsystems: SystemData[];
  connections: ConnectionData[];
  exposed_inputs: SystemInputSpec[];
  exposed_outputs: SystemOutputSpec[];
  interface_aliases: InterfaceAlias[];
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
  source?: "state" | "input";
  default?: unknown;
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
