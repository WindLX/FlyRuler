// Server response types matching FlyRuler SystemIR schema.

export interface PortDecl {
  name: string
  path: string
  dim: number[]
  dtype: 'Float' | 'Bool'
  kind: 'input' | 'output' | 'state' | 'discrete_state' | 'param'
  description: string
  unit: string
  manifold?: 'Euclidean' | 'SO3'
  representation?: 'Quaternion' | 'RotationMatrix'
  default_value?: unknown
}

export interface PortIr {
  name: string
  path: string
  dim: number[]
  dtype: 'Float' | 'Bool'
  description: string
  unit: string
  signal_kind?: 'system_input' | 'system_output'
  default_value?: unknown
  manifold?: 'Euclidean' | 'SO3'
  representation?: 'Quaternion' | 'RotationMatrix'
  expr?: unknown
}

export interface BlockData {
  key: string
  type_id: string
  config: Record<string, unknown>
  inputs: Record<string, PortDecl>
  outputs: Record<string, PortDecl>
  states: Record<string, PortDecl>
  discrete_states: Record<string, PortDecl>
  params: Record<string, PortDecl>
  output_exprs: Record<string, unknown>
  dynamics: Record<string, unknown>
  next_step: Record<string, unknown>
  constraints: Record<string, unknown>
  effects: Record<string, unknown>
  jacobian?: JacobianRequest
}

export interface JacobianRequest {
  name: string
  scope_path: string
  block_path: string
  result_path: string
  output_path: string
  wrt_path: string
  output_dim: number[]
  wrt_dim: number[]
  output_manifold: 'Euclidean' | 'SO3'
  wrt_manifold: 'Euclidean' | 'SO3'
  output_representation?: 'Quaternion' | 'RotationMatrix' | null
  wrt_representation?: 'Quaternion' | 'RotationMatrix' | null
}

export interface ConnectionData {
  src: string
  dst: string
}

export interface ResourceMeta {
  path: string
  name: string
  kind: string
  input_dims: number[][]
  output_dim: number[] | null
  value_shape: number[] | null
  grid_shape: number[] | null
  method: string
}

export interface SystemData {
  schema: 'fly-ruler.system-ir'
  name: string
  blocks: Record<string, BlockData>
  connections: ConnectionData[]
  system_inputs: PortIr[]
  system_outputs: PortIr[]
  resources: Record<string, ResourceMeta>
  subsystems: SystemData[]
}

export type PortKind = 'input' | 'output' | 'state' | 'discrete_state' | 'param'

export interface PortData {
  name: string
  kind: PortKind
  dtype: string
  dim: number[]
  description: string
  unit: string
  manifold?: string
  representation?: 'Quaternion' | 'RotationMatrix'
  default_value?: unknown
}

export interface GraphNode {
  id: string
  type: 'block' | 'expression' | 'subsystem' | 'exposedInput' | 'exposedOutput'
  position: { x: number; y: number }
  data: {
    name: string
    path: string
    typeId?: string
    ports: PortData[]
    config?: Record<string, unknown>
    blockCount?: number
    subsystemCount?: number
    synthetic?: boolean
    semanticKind:
      | 'block'
      | 'subsystem'
      | 'expr'
      | 'effect'
      | 'jacobian'
      | 'exposedInput'
      | 'exposedOutput'
  }
}

export interface GraphEdge {
  id: string
  source: string
  target: string
  sourceHandle?: string
  targetHandle?: string
}

export type ThemeMode = 'dark' | 'light'

export interface ToastItem {
  id: string
  title: string
  description?: string
  tone: 'info' | 'success' | 'warning' | 'danger'
}

export interface DialogPayload {
  kind: string
  [key: string]: unknown
}
