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

export interface PortRef {
  path: string;
}

export interface ExposedPortData {
  name: string;
  target: PortRef;
}

export interface BlockData {
  name: string;
  type_id: string;
  config: Record<string, unknown>;
  ports: PortData[];
  ui_data: Record<string, unknown>;
}

export interface ConnectionData {
  src: PortRef;
  dst: PortRef;
}

export interface SystemData {
  name: string;
  subsystems: SystemData[];
  blocks: BlockData[];
  connections: ConnectionData[];
  exposed_inputs: ExposedPortData[];
  exposed_outputs: ExposedPortData[];
  ui_data: Record<string, unknown>;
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

export interface SystemGraph {
  nodes: GraphNode[];
  edges: GraphEdge[];
  name: string;
  raw: SystemData;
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
