// 模块职责：定义前端视图模型所使用的类型；系统 IR 的字段定义统一从
// `server/schema.ts` 复用，避免服务端与前端各写一份而逐渐漂移。

export type {
  BlockData,
  ConnectionData,
  JacobianRequest,
  Manifold,
  PortDecl,
  PortIr,
  ResourceMeta,
  SO3Representation,
  SystemData,
} from '../../server/schema.ts'

/** 端口类别，与 core `PortDecl.kind` 一一对应。 */
export type PortKind = 'input' | 'output' | 'state' | 'discrete_state' | 'param'

/**
 * 节点上展示的端口视图模型：在 `PortDecl` 基础上把 `manifold` 放宽为字符串，
 * 并保留 SO(3) 的存储表示，供画布与检查器按类别过滤与着色。
 */
export interface PortData {
  /** 端口短名，也是 Vue Flow 上 handle 的 id。 */
  name: string
  /** 端口类别，决定它渲染成可连接 handle 还是只读信息行。 */
  kind: PortKind
  /** 数值类型名称，仅用于展示。 */
  dtype: string
  /** 每个维度的长度，标量为 `[1]`。 */
  dim: number[]
  /** 面向使用者的说明文本，可为空串。 */
  description: string
  /** 物理单位；无量纲时为空串。 */
  unit: string
  /** 流形名称；此处放宽为字符串，未知流形只影响标签不影响布局。 */
  manifold?: string
  /** SO(3) 端口的存储表示，例如 `Quaternion` 或 `RotationMatrix`。 */
  representation?: 'Quaternion' | 'RotationMatrix'
  /** 端口默认值，用于参数行的只读预览。 */
  default_value?: unknown
}

/**
 * 画布上的一个节点。`type` 决定渲染哪个组件，`semanticKind` 表示它代表的语义
 * 对象；expression mini node 只改变呈现粒度，不改变真实连接关系。
 */
export interface GraphNode {
  /** 节点唯一 id，取自 core 的完整路径。 */
  id: string
  /** 节点渲染类型，对应 `components/graph/` 下的组件。 */
  type: 'block' | 'expression' | 'subsystem' | 'exposedInput' | 'exposedOutput'
  /** 由 dagre 自动布局计算出的画布坐标。 */
  position: { x: number; y: number }
  /** 节点内容，供对应组件渲染。 */
  data: {
    /** 展示名，通常是块名或子系统名。 */
    name: string
    /** core 完整路径，用于连接匹配与面包屑导航。 */
    path: string
    /** 块类型标识，取自 `BlockData.type_id`。 */
    typeId?: string
    /** 节点上的端口列表，顺序沿用 core 的声明顺序。 */
    ports: PortData[]
    /** 块的配置字典，可在检查器里只读查看。 */
    config?: Record<string, unknown>
    /** 子系统包含的块数量，用于折叠视图。 */
    blockCount?: number
    /** 子系统包含的子子系统数量，用于折叠视图。 */
    subsystemCount?: number
    /** 是否为界面合成的端口节点，而非 core 里的真实块。 */
    synthetic?: boolean
    /** 语义类别，决定节点配色与检查器分组。 */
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

/** 画布上的一条边；两端由节点 id 加端口 handle id 唯一确定。 */
export interface GraphEdge {
  /** 边唯一 id。 */
  id: string
  /** 源节点 id。 */
  source: string
  /** 目标节点 id。 */
  target: string
  /** 源端口名，对应节点上的 handle id。 */
  sourceHandle?: string
  /** 目标端口名，对应节点上的 handle id。 */
  targetHandle?: string
}

/** 界面主题模式，持久化在 `uiStore` 内。 */
export type ThemeMode = 'dark' | 'light'

/** 一条浮层提示；`tone` 决定配色，由 `BaseToastRegion` 呈现。 */
export interface ToastItem {
  /** 提示唯一 id，用于去重与关闭。 */
  id: string
  /** 提示标题，必填。 */
  title: string
  /** 补充说明，可省略。 */
  description?: string
  /** 语气，对应成功、信息、警告或危险配色。 */
  tone: 'info' | 'success' | 'warning' | 'danger'
}

/** 通用对话框载荷；`kind` 决定对话框形态，其余字段由该形态自行约定。 */
export interface DialogPayload {
  /** 对话框种类标识。 */
  kind: string
  /** 其余形态相关字段。 */
  [key: string]: unknown
}
