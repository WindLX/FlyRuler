export interface PortSpec {
  name: string;
  shape: number[];
  unit?: string;
}

export interface BlockDefinition {
  inputs: Record<string, PortSpec>;
  outputs: Record<string, PortSpec>;
  states: Record<string, any>;
  params: Record<string, any>;
}

export interface BlockMetadata {
  type_id: string;
  category: string;
  doc: string;
  config_schema: any; // JSON Schema
  is_configless: boolean;
  static_definition?: BlockDefinition;
}

// Vue Flow 节点的数据载荷
export interface BlockNodeData {
  label: string;
  type_id: string;
  config: Record<string, any>;
  definition: BlockDefinition; // 核心：决定了显示多少个端口
}
