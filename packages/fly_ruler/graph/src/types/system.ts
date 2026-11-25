/** core 系统 IR 的前端数据契约；不含执行计划与独立数值载荷。 */

/** SO(3) 流形的存储表示形式，由 core 依据端口维度推导，不是任意可选项。 */
export type SO3Representation = 'Quaternion' | 'RotationMatrix'

/** 变量所在流形：`Euclidean` 是普通向量空间，`SO3` 是姿态流形。 */
export type Manifold = 'Euclidean' | 'SO3'

/**
 * 端口声明，对应 core `PortDecl` 的序列化结果，描述块接口里的一个输入、输出、
 * 状态、离散状态或参数。
 */
export interface PortDecl {
  /** 端口在所属块或系统内的短名。 */
  name: string
  /** 编译期完整路径，保持 core 的 `owner::port` 路径语义。 */
  path: string
  /** 每个维度的长度，标量为 `[1]`。 */
  dim: number[]
  /** 数值类型；`Float` 为浮点向量，`Bool` 为布尔量。 */
  dtype: 'Float' | 'Bool'
  /** 端口类别，决定它在界面上的连接与展示方式。 */
  kind: 'input' | 'output' | 'state' | 'dstate' | 'param'
  /** 面向使用者的说明文本，可为空串。 */
  description: string
  /** 物理单位；无量纲时为空串。 */
  unit: string
  /** 流形类型，缺省表示欧氏空间。 */
  manifold?: Manifold
  /** SO(3) 流形端口的存储表示，仅在 `manifold` 为 `SO3` 时由 core 给出。 */
  representation?: SO3Representation
  /** 端口默认值，类型由端口维度与数据类型决定。 */
  default_value?: unknown
}

/**
 * 系统 IR 的输入输出端口，对应 core `PortIr`；比 `PortDecl` 少一个 `kind`，
 * 多出系统级信号方向与表达式来源。
 */
export interface PortIr {
  /** 端口短名。 */
  name: string
  /** 系统级完整路径。 */
  path: string
  /** 每个维度的长度。 */
  dim: number[]
  /** 数值类型。 */
  dtype: 'Float' | 'Bool'
  /** 面向使用者的说明文本。 */
  description: string
  /** 物理单位；无量纲时为空串。 */
  unit: string
  /** 信号方向：系统输入或系统输出。 */
  signal_kind?: 'system_input' | 'system_output'
  /** 端口默认值。 */
  default_value?: unknown
  /** 流形类型，缺省表示欧氏空间。 */
  manifold?: Manifold
  /** SO(3) 流形端口的存储表示。 */
  representation?: SO3Representation
  /** 该端口由表达式绑定时保留的表达式原文，用于前端只读展示。 */
  expr?: unknown
}

/** 一次 Jacobi 矩阵请求，描述对哪个块、对哪个输出、关于哪些变量求导。 */
export interface JacobianRequest {
  /** 请求名，在所属系统内唯一。 */
  name: string
  /** 请求所在的子系统路径。 */
  scope_path: string
  /** 被求导的块路径。 */
  block_path: string
  /** 求导结果的存放路径。 */
  result_path: string
  /** 作为被求导量的输出端口路径。 */
  output_path: string
  /** 作为求导自变量的输入、状态或参数路径。 */
  wrt_path: string
  /** 输出量的维度形状。 */
  output_dim: number[]
  /** 自变量的维度形状。 */
  wrt_dim: number[]
  /** 输出量所在流形，决定是否按 SO(3) 切空间处理。 */
  output_manifold: Manifold
  /** 自变量所在流形。 */
  wrt_manifold: Manifold
  /** 输出量为 SO(3) 时的存储表示；非 SO(3) 时为 `null` 或缺省。 */
  output_representation?: SO3Representation | null
  /** 自变量为 SO(3) 时的存储表示；非 SO(3) 时为 `null` 或缺省。 */
  wrt_representation?: SO3Representation | null
}

/** 诊断量的逻辑类型、物理单位与语义说明，不改变数值缓冲区类型。 */
export interface EffectMetadata {
  dtype: 'Float' | 'Bool'
  unit: string
  description: string
}

/**
 * 系统 IR 里的一个块，携带它的接口、配置与全部计算描述；界面据此生成节点与端口。
 */
export interface BlockData {
  /** 声明函数的说明文本；旧产物可能未提供。 */
  description?: string
  /** 块实例键，在同一系统内唯一。 */
  key: string
  /** 块类型标识，取自块工厂注册名，用于着色与分组。 */
  type_id: string
  /** 块的配置字典，内容由块工厂自定义。 */
  config: Record<string, unknown>
  /** 输入端口，按端口名索引。 */
  inputs: Record<string, PortDecl>
  /** 输出端口，按端口名索引。 */
  outputs: Record<string, PortDecl>
  /** 连续状态，按状态名索引。 */
  states: Record<string, PortDecl>
  /** 离散状态，按状态名索引。 */
  discrete_states: Record<string, PortDecl>
  /** 参数，按参数名索引。 */
  params: Record<string, PortDecl>
  /** 每个输出的表达式描述，用于界面区分 Expr 节点。 */
  output_exprs: Record<string, unknown>
  /** 连续时间微分方程描述。 */
  dynamics: Record<string, unknown>
  /** 离散时间步进描述。 */
  next_step: Record<string, unknown>
  /** 约束描述，例如限幅。 */
  constraints: Record<string, unknown>
  /** 本次构建保留的诊断量表达式，按局部名称索引。 */
  effects: Record<string, unknown>
  /** 按诊断名索引的声明信息；较早的系统 IR 快照可不包含。 */
  effect_metadata?: Record<string, EffectMetadata>
  /** 系统级诊断在合成块中的局部名称到公开路径的映射。 */
  effect_output_paths?: Record<string, string>
  /** 可选 Jacobi 矩阵请求；存在时界面展示紧凑的 JAC 节点。 */
  jacobian?: JacobianRequest
}

/** 一条端口连接；`src` 与 `dst` 都是 core 的完整端口路径。 */
export interface ConnectionData {
  /** 源端口路径。 */
  src: string
  /** 目标端口路径。 */
  dst: string
}

/** 外部数值资源（如气动表）的元信息；只描述形状与查询方式，不含载荷本身。 */
export interface ResourceMeta {
  /** 资源在产物中的路径。 */
  path: string
  /** 资源名。 */
  name: string
  /** 资源种类，由 core 定义。 */
  kind: string
  /** 各组输入的维度形状。 */
  input_dims: number[][]
  /** 输出维度形状；无输出时为 `null`。 */
  output_dim: number[] | null
  /** 取值张量形状；标量资源为 `null`。 */
  value_shape: number[] | null
  /** 网格形状；非网格资源为 `null`。 */
  grid_shape: number[] | null
  /** 查询方法名，例如线性插值。 */
  method: string
}

/**
 * 一个（子）系统的完整 IR：块、连接、对外端口、外部资源与递归嵌套的子系统。
 * 界面把顶层对象摊平成节点与边，并据此支持层级导航。
 */
export interface SystemData {
  /** 声明函数的说明文本；旧产物可能未提供。 */
  description?: string
  /** 固定模式标识，用于版本判别。 */
  schema: 'fly-ruler.system-ir'
  /** 根系统的整树诊断目录：公开路径到组。缺省表示旧快照的组未知。 */
  effect_catalog?: Record<string, string>
  /** 系统名。 */
  name: string
  /** 本层块集合，按键索引。 */
  blocks: Record<string, BlockData>
  /** 本层连接列表。 */
  connections: ConnectionData[]
  /** 系统级输入。 */
  system_inputs: PortIr[]
  /** 系统级输出。 */
  system_outputs: PortIr[]
  /** 本层引用的外部数值资源。 */
  resources: Record<string, ResourceMeta>
  /** 递归嵌套的子系统。 */
  subsystems: SystemData[]
}
