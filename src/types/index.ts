// Server response types matching FlyRuler SystemIR schema.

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

export interface PortMeta extends PortSpecBase {
  path: string;
  expr?: unknown;
}

export interface BlockInterface {
  inputs: Record<string, InputSpec>;
  outputs: Record<string, OutputSpec>;
  states: Record<string, StateSpec>;
  discrete_states: Record<string, DiscreteStateSpec>;
  params: Record<string, ParamSpec>;
}

export type SystemInputSpec = PortMeta;
export type SystemOutputSpec = PortMeta;
export type BlockDefinition = BlockInterface;

export interface BlockData {
  name?: string;
  key: string;
  type_id: string;
  config: Record<string, unknown>;
  interface: BlockInterface;
  outputs: Record<string, unknown>;
  dynamics: Record<string, unknown>;
  next_step: Record<string, unknown>;
  constraints: Record<string, unknown>;
  effects: Record<string, unknown>;
}

export interface ConnectionData {
  src: string;
  dst: string;
}

export interface ResourceMeta {
  path: string;
  name: string;
  kind: string;
  data: Record<string, unknown>;
}

export interface SystemData {
  schema: "fly-ruler.system-ir";
  name: string;
  blocks: Record<string, BlockData>;
  connections: ConnectionData[];
  system_inputs: PortMeta[];
  system_outputs: PortMeta[];
  resources: Record<string, ResourceMeta>;
  implicit_connections: ConnectionData[];
}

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
