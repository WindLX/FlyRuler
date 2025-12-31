export interface PortSpec {
  name: string;
  shape: number[];
  unit?: string;
  description?: string;
  optional: boolean;
}

const ManifoldType = {
  EUCLIDEAN: "euclidean",
  QUATERNION: "quaternion",
} as const;

export type ManifoldType = (typeof ManifoldType)[keyof typeof ManifoldType];

export interface StateSpec {
  name: string;
  shape: number[];
  unit?: string;
  description?: string;
  manifold: ManifoldType;
}

export interface ParamSpec {
  name: string;
  shape: number[];
  unit?: string;
  description?: string;
  default: any;
}

export interface BlockDefinition {
  inputs: Record<string, PortSpec>;
  outputs: Record<string, PortSpec>;
  states: Record<string, StateSpec>;
  params: Record<string, ParamSpec>;
}

export interface BlockMetadata {
  type_id: string;
  category: string;
  doc: string;
  config_schema: any;
  is_configless: boolean;
  static_definition?: BlockDefinition;
}

export interface BlockNodeData {
  label: string;
  type_id: string;
  category?: string;
  is_configless: boolean;
  config_schema: any;
  config: Record<string, any>;
  params: Record<string, any>;
  definition: BlockDefinition;
}
