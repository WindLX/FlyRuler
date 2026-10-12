// 模块职责：把后端返回的系统 IR 转成画布视图模型（节点、边、选中项），并维护
// 子系统下钻路径、表达式节点开关与加载状态。

import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import { currentDocumentStoreId } from '@/composables/documentContext'
import type {
  BlockData,
  BreadcrumbEntry,
  ConnectionEntry,
  GraphEdge,
  GraphNode,
  HighlightState,
  JacobianEntry,
  PathOption,
  PortData,
  PortKind,
  SystemData,
} from '@/modelgraph/types'
import {
  leafName,
  rankPathOptions,
  relativePortRef,
  syntheticLeafName,
} from '@/modelgraph/utils/path'

/**
 * 把一个端口规格（IR 中的 input/output/state/param 条目）转成视图用的 `PortData`。
 *
 * @param spec 后端 IR 中的端口规格。
 * @returns 画布端口视图模型，`manifold`、`representation`、`default_value` 按原样透传。
 */
function specToPort(spec: {
  path?: string
  name: string
  kind: string
  dim: number[]
  dtype: string
  description: string
  unit: string
  manifold?: string
  representation?: 'Quaternion' | 'RotationMatrix'
  default_value?: unknown
}): PortData {
  return {
    name: spec.name,
    path: spec.path,
    kind: spec.kind as PortKind,
    dtype: spec.dtype,
    dim: spec.dim,
    description: spec.description,
    unit: spec.unit,
    manifold: spec.manifold,
    representation: spec.representation,
    default_value: spec.default_value,
  }
}

/**
 * 汇总一个块的全部端口，顺序为输入、输出、连续状态、离散状态、参数。
 *
 * @param block 块数据。
 * @returns 该块所有端口组成的扁平数组。
 */
function flattenPorts(block: BlockData): PortData[] {
  const ports: PortData[] = []
  for (const s of Object.values(block.inputs ?? {})) ports.push(specToPort(s))
  for (const s of Object.values(block.outputs ?? {})) ports.push(specToPort(s))
  for (const s of Object.values(block.states ?? {})) ports.push(specToPort(s))
  for (const s of Object.values(block.discrete_states ?? {})) ports.push(specToPort(s))
  for (const s of Object.values(block.params ?? {})) ports.push(specToPort(s))
  return ports
}

/**
 * 按最后一个 `::` 拆开端口引用。
 *
 * @param path 形如 `A/B::u` 的端口引用；不含 `::` 时整体视为 owner。
 * @returns 宿主路径与端口名，端口名可能为空串。
 */
function splitPortRef(path: string): { owner: string; port: string } {
  const idx = path.lastIndexOf('::')
  if (idx < 0) return { owner: path, port: '' }
  return { owner: path.slice(0, idx), port: path.slice(idx + 2) }
}

/**
 * 判断路径是否指向表达式（表达式节点的合成路径）。
 *
 * @param path 节点路径。
 * @returns 路径中含 `._expr_` 或 `::_expr_` 时为 `true`。
 */
function isSyntheticPath(path: string): boolean {
  return path.includes('._expr_') || path.includes('::_expr_')
}

/**
 * 推断块在画布上的语义分类，用于选择节点组件与折叠策略。
 *
 * @param path 块路径。
 * @param block 块数据。
 * @returns `jacobian`、`effect`、`expr` 或普通 `block`。
 */
function blockSemanticKind(
  path: string,
  block: BlockData,
): 'block' | 'expr' | 'effect' | 'jacobian' {
  if (block.type_id === 'Jacobian' && block.jacobian !== undefined) return 'jacobian'
  if (block.type_id === 'Effect') return 'effect'
  if (block.type_id === 'Expr' || isSyntheticPath(path)) return 'expr'
  return 'block'
}

/**
 * 判断当前是否运行在开发模式（Vite `import.meta.env.DEV`）。
 *
 * @returns 开发模式返回 `true`。
 */
function isDevMode(): boolean {
  const meta = import.meta as ImportMeta & { env?: { DEV?: boolean } }
  return meta.env?.DEV === true
}

/**
 * 推导一个系统在 IR 中的路径：优先取首个系统输入的宿主，其次首个系统输出，
 * 都没有时退回系统名。
 *
 * @param sys 系统数据。
 * @returns 该系统在 IR 中的路径。
 */
function systemPath(sys: SystemData): string {
  const firstInput = sys.system_inputs[0]?.path
  if (firstInput) return splitPortRef(firstInput).owner
  const firstOutput = sys.system_outputs[0]?.path
  if (firstOutput) return splitPortRef(firstOutput).owner
  return sys.name
}

/**
 * 在父系统的直接子系统中按名称或路径查找。
 *
 * @param parent 父系统。
 * @param idOrName 子系统名或其在 IR 中的路径。
 * @returns 命中的子系统，未找到时为 `null`。
 */
function findSubsystem(parent: SystemData, idOrName: string): SystemData | null {
  return (
    parent.subsystems.find(
      (subsystem) => subsystem.name === idOrName || systemPath(subsystem) === idOrName,
    ) ?? null
  )
}

/**
 * 从根系统出发查找一条子系统路径对应的下钻链。
 *
 * 先按完整路径精确匹配，未命中再退回按叶子名匹配；两种情况都取先序遍历遇到的
 * 第一个候选，因此同名子系统以更靠前的一支为准。
 *
 * @param root 根系统。
 * @param target 用户输入的子系统路径或叶子名；空白串不匹配。
 * @returns 从根到目标的路径数组（目标即根系统时为空数组），未找到时为 `null`。
 */
function findPathChain(root: SystemData, target: string): string[] | null {
  const normalized = target.trim()
  if (!normalized) return null
  const rootPath = systemPath(root)
  if (normalized === rootPath || normalized === leafName(rootPath)) return []

  const walk = (sys: SystemData, chain: string[], byLeafName: boolean): string[] | null => {
    for (const subsystem of sys.subsystems) {
      const path = systemPath(subsystem)
      const next = [...chain, path]
      const hit = byLeafName
        ? leafName(path) === normalized || subsystem.name === normalized
        : path === normalized
      if (hit) return next
      const found = walk(subsystem, next, byLeafName)
      if (found) return found
    }
    return null
  }

  return walk(root, [], false) ?? walk(root, [], true)
}

/**
 * 展开整棵子系统树，生成面包屑自动补全使用的候选路径清单。
 *
 * @param root 根系统。
 * @returns 按先序排列的候选路径，`label` 形如 `Root/Plant/Engine`。
 */
function collectPathOptions(root: SystemData): PathOption[] {
  const options: PathOption[] = []
  const walk = (sys: SystemData, depth: number, prefix: string) => {
    for (const subsystem of sys.subsystems) {
      const path = systemPath(subsystem)
      const name = leafName(path)
      const label = `${prefix}${name}`
      options.push({ path, name, label, depth })
      walk(subsystem, depth + 1, `${label}/`)
    }
  }
  walk(root, 1, `${leafName(systemPath(root))}/`)
  return options
}

/**
 * 把子系统对外暴露的输入输出整理成端口列表。
 *
 * @param subsystem 子系统数据。
 * @returns 输入端口在前、输出端口在后的 `PortData` 数组。
 */
function subsystemPorts(subsystem: SystemData): PortData[] {
  const ports: PortData[] = []
  for (const port of subsystem.system_inputs) {
    ports.push({
      name: port.name,
      path: port.path,
      kind: 'input',
      dtype: port.dtype,
      dim: port.dim,
      description: port.description,
      unit: port.unit,
      manifold: port.manifold,
      representation: port.representation,
    })
  }
  for (const port of subsystem.system_outputs) {
    ports.push({
      name: port.name,
      path: port.path,
      kind: 'output',
      dtype: port.dtype,
      dim: port.dim,
      description: port.description,
      unit: port.unit,
      manifold: port.manifold,
      representation: port.representation,
    })
  }
  return ports
}

/**
 * 系统状态 store：持有整棵系统 IR 与下钻路径，并派生出当前层级要渲染的节点、
 * 边以及右侧检视面板所需的选中项。
 *
 * 下钻通过 `pathStack` 记录从根到当前子系统的路径；表达式节点默认折叠为
 * `expression` 节点，可用 `setShowExpressionNodes` 展开。
 */
export function useSystemStore() {
  const documentId = currentDocumentStoreId()
  return defineStore(`graphSystem:${documentId}`, () => {
    /** 完整系统 IR，加载完成前为 `null`。 */
    const system = ref<SystemData | null>(null)
    /** 是否正在请求 `/api/system`。 */
    const loading = ref(false)
    /** 加载失败信息，成功时为 `null`。 */
    const error = ref<string | null>(null)
    /** 当前选中的节点 id（块路径、子系统路径或 `__in_`/`__out_` 前缀）。 */
    const selectedNodeId = ref<string | null>(null)
    const selectedPortPath = ref<string | null>(null)
    /** 当前选中的画布边 id：真实连接为 `e_<下标>`，Jacobian 虚拟边为 `jac_<序号>`。 */
    const selectedEdgeId = ref<string | null>(null)
    /** 当前被悬停的节点 id；悬停只做临时高亮，不改变持久选中态。 */
    const hoveredNodeId = ref<string | null>(null)
    /** 当前被悬停的边 id；悬停只做临时高亮。 */
    const hoveredEdgeId = ref<string | null>(null)
    /** 从根到当前子系统的路径栈，空数组表示根层级。 */
    const pathStack = ref<string[]>([])
    /** 是否把表达式节点展开为完整块节点。 */
    const showExpressionNodes = ref(false)

    /** 按 `pathStack` 逐级下钻后当前所在的系统。 */
    const currentSystem = computed<SystemData | null>(() => {
      let current = system.value
      for (const path of pathStack.value) {
        if (!current) return null
        current = findSubsystem(current, path)
      }
      return current
    })

    /** 当前系统在 IR 中的路径，未加载时为 `''`。 */
    const currentSystemPath = computed(() => {
      const sys = currentSystem.value
      return sys ? systemPath(sys) : ''
    })

    /** 当前层级要渲染的节点：块、子系统、被引用的表达式与系统级输入输出。 */
    const currentNodes = computed<GraphNode[]>(() => {
      const sys = currentSystem.value
      if (!sys) return []

      const nodes: GraphNode[] = []

      for (const [path, block] of Object.entries(sys.blocks)) {
        const semanticKind = blockSemanticKind(path, block)
        const synthetic = semanticKind !== 'block'
        const ports = flattenPorts(block)
        if (block.jacobian) {
          ports.unshift(
            {
              name: 'output',
              kind: 'input',
              dtype: 'Float',
              dim: block.jacobian.output_dim,
              description: `Derivative target: ${block.jacobian.output_path}`,
              unit: '',
              manifold: block.jacobian.output_manifold,
              representation: block.jacobian.output_representation ?? undefined,
            },
            {
              name: 'wrt',
              kind: 'input',
              dtype: 'Float',
              dim: block.jacobian.wrt_dim,
              description: `Differentiation coordinate: ${block.jacobian.wrt_path}`,
              unit: '',
              manifold: block.jacobian.wrt_manifold,
              representation: block.jacobian.wrt_representation ?? undefined,
            },
          )
        }
        nodes.push({
          id: path,
          type: synthetic && !showExpressionNodes.value ? 'expression' : 'block',
          position: { x: 0, y: 0 },
          data: {
            name: synthetic ? syntheticLeafName(path) : leafName(path),
            path,
            typeId: block.type_id,
            ports,
            config: block.config,
            synthetic,
            semanticKind,
          },
        })
      }

      for (const subsystem of sys.subsystems) {
        const path = systemPath(subsystem)
        nodes.push({
          id: path,
          type: 'subsystem',
          position: { x: 0, y: 0 },
          data: {
            name: leafName(path),
            path,
            ports: subsystemPorts(subsystem),
            blockCount: Object.keys(subsystem.blocks).length,
            subsystemCount: subsystem.subsystems.length,
            semanticKind: 'subsystem',
          },
        })
      }

      for (const exp of sys.system_inputs) {
        nodes.push({
          id: `__in_${exp.name}`,
          type: 'exposedInput',
          position: { x: 0, y: 0 },
          data: {
            name: exp.name,
            path: exp.path,
            ports: [
              {
                name: exp.name,
                path: exp.path,
                kind: 'output' as PortKind,
                dtype: exp.dtype,
                dim: exp.dim,
                description: exp.description,
                unit: exp.unit,
              },
            ],
            semanticKind: 'exposedInput',
          },
        })
      }

      for (const exp of sys.system_outputs) {
        nodes.push({
          id: `__out_${exp.name}`,
          type: 'exposedOutput',
          position: { x: 0, y: 0 },
          data: {
            name: exp.name,
            path: exp.path,
            ports: [
              {
                name: exp.name,
                path: exp.path,
                kind: 'input' as PortKind,
                dtype: exp.dtype,
                dim: exp.dim,
                description: exp.description,
                unit: exp.unit,
              },
            ],
            semanticKind: 'exposedOutput',
          },
        })
      }

      return nodes
    })

    /**
     * 当前层级的连接：IR 连接直接映射，并把系统级输入输出重定向到 `__in_`/`__out_`
     * 节点；Jacobian 块额外补出 `output`、`wrt` 两条虚拟输入边，沿连接链回溯到
     * 真正的信号源。开发模式下会告警被丢弃的悬空边。
     */
    const currentEdges = computed<GraphEdge[]>(() => {
      const sys = currentSystem.value
      if (!sys) return []

      const nodeIds = new Set(currentNodes.value.map((node) => node.id))
      const ownerPath = systemPath(sys)
      const rawEdges: GraphEdge[] = []

      for (let i = 0; i < sys.connections.length; i++) {
        const conn = sys.connections[i]
        if (!conn) continue
        const src = splitPortRef(conn.src)
        const dst = splitPortRef(conn.dst)
        const srcIsSystemInput =
          src.owner === ownerPath && sys.system_inputs.some((p) => p.name === src.port)
        const dstIsSystemOutput =
          dst.owner === ownerPath && sys.system_outputs.some((p) => p.name === dst.port)
        const source = srcIsSystemInput ? `__in_${src.port}` : src.owner
        const target = dstIsSystemOutput ? `__out_${dst.port}` : dst.owner
        rawEdges.push({
          id: `e_${i}`,
          source,
          target,
          sourceHandle: src.port,
          targetHandle: dst.port,
        })
      }

      const connectionSources = new Map(
        sys.connections.map((connection) => [connection.dst, connection.src]),
      )
      let jacobianEdgeIndex = 0
      for (const [path, block] of Object.entries(sys.blocks)) {
        if (!block.jacobian) continue
        for (const [role, requestedPath] of [
          ['output', block.jacobian.output_path],
          ['wrt', block.jacobian.wrt_path],
        ] as const) {
          let sourcePath = requestedPath
          const visited = new Set<string>()
          while (connectionSources.has(sourcePath) && !visited.has(sourcePath)) {
            visited.add(sourcePath)
            sourcePath = connectionSources.get(sourcePath)!
          }
          const sourceRef = splitPortRef(sourcePath)
          const sourceIsSystemInput =
            sourceRef.owner === ownerPath &&
            sys.system_inputs.some((port) => port.name === sourceRef.port)
          rawEdges.push({
            id: `jac_${jacobianEdgeIndex++}`,
            source: sourceIsSystemInput ? `__in_${sourceRef.port}` : sourceRef.owner,
            target: path,
            sourceHandle: sourceRef.port,
            targetHandle: role,
          })
        }
      }

      if (isDevMode()) {
        const missing = rawEdges.filter(
          (edge) => !nodeIds.has(edge.source) || !nodeIds.has(edge.target),
        )
        if (missing.length > 0) {
          console.warn(`[fr-graph] dropped ${missing.length} edges with missing nodes`, missing)
        }
      }

      return rawEdges.filter((edge) => nodeIds.has(edge.source) && nodeIds.has(edge.target))
    })

    /**
     * 当前层级真实连接的侧栏视图模型，按 `SystemData.connections` 顺序排列；每条
     * 条目的 `edgeId` 与 `currentEdges` 里的 `e_<下标>` 一一对应。
     */
    const connectionEntries = computed<ConnectionEntry[]>(() => {
      const sys = currentSystem.value
      if (!sys) return []
      const ownerPath = systemPath(sys)
      const currentPath = currentSystemPath.value
      const entries: ConnectionEntry[] = []

      for (let i = 0; i < sys.connections.length; i++) {
        const conn = sys.connections[i]
        if (!conn) continue
        const src = splitPortRef(conn.src)
        const dst = splitPortRef(conn.dst)
        const srcIsSystemInput =
          src.owner === ownerPath && sys.system_inputs.some((p) => p.name === src.port)
        const dstIsSystemOutput =
          dst.owner === ownerPath && sys.system_outputs.some((p) => p.name === dst.port)
        entries.push({
          edgeId: `e_${i}`,
          index: i,
          src: conn.src,
          dst: conn.dst,
          srcLabel: relativePortRef(conn.src, currentPath),
          dstLabel: relativePortRef(conn.dst, currentPath),
          source: srcIsSystemInput ? `__in_${src.port}` : src.owner,
          target: dstIsSystemOutput ? `__out_${dst.port}` : dst.owner,
          sourcePort: src.port,
          targetPort: dst.port,
          srcExposed: srcIsSystemInput,
          dstExposed: dstIsSystemOutput,
        })
      }

      return entries
    })

    /**
     * 当前层级 Jacobian 虚拟依赖的侧栏视图模型。遍历顺序与 `currentEdges` 生成
     * `jac_<序号>` 的顺序一致（块按 IR 插入序、每个块先 `output` 后 `wrt`），因此
     * `edgeId` 可以直接与画布上的虚拟边对齐。
     */
    const jacobianEntries = computed<JacobianEntry[]>(() => {
      const sys = currentSystem.value
      if (!sys) return []
      const ownerPath = systemPath(sys)
      const currentPath = currentSystemPath.value
      const connectionSources = new Map(
        sys.connections.map((connection) => [connection.dst, connection.src]),
      )
      const entries: JacobianEntry[] = []
      let index = 0

      for (const [path, block] of Object.entries(sys.blocks)) {
        if (!block.jacobian) continue
        for (const [role, requestedPath] of [
          ['output', block.jacobian.output_path],
          ['wrt', block.jacobian.wrt_path],
        ] as const) {
          let sourcePath = requestedPath
          const visited = new Set<string>()
          while (connectionSources.has(sourcePath) && !visited.has(sourcePath)) {
            visited.add(sourcePath)
            sourcePath = connectionSources.get(sourcePath)!
          }
          const sourceRef = splitPortRef(sourcePath)
          const sourceIsSystemInput =
            sourceRef.owner === ownerPath &&
            sys.system_inputs.some((port) => port.name === sourceRef.port)
          entries.push({
            edgeId: `jac_${index++}`,
            role,
            blockPath: path,
            name: block.jacobian.name,
            src: sourcePath,
            dst: `${path}::${role}`,
            srcLabel: relativePortRef(sourcePath, currentPath),
            dstLabel: `${syntheticLeafName(path)}::${role}`,
            source: sourceIsSystemInput ? `__in_${sourceRef.port}` : sourceRef.owner,
            target: path,
            sourcePort: sourceRef.port,
            targetPort: role,
            srcExposed: sourceIsSystemInput,
            request: block.jacobian,
          })
        }
      }

      return entries
    })

    /** 选中边对应的一条真实连接；选中的是虚拟边或未选中时为 `null`。 */
    const selectedConnection = computed<ConnectionEntry | null>(() => {
      const id = selectedEdgeId.value
      if (!id) return null
      return connectionEntries.value.find((entry) => entry.edgeId === id) ?? null
    })

    /** 选中边对应的一条 Jacobian 虚拟依赖；未选中虚拟边时为 `null`。 */
    const selectedJacobian = computed<JacobianEntry | null>(() => {
      const id = selectedEdgeId.value
      if (!id) return null
      return jacobianEntries.value.find((entry) => entry.edgeId === id) ?? null
    })

    /**
     * 把一条端口引用解析成完整端口声明，用于让连接检视复用端口卡片。
     *
     * @param ref 端口引用，形如 `A/B::u`。
     * @param role `source` 取输出侧端口，`target` 取输入侧端口。
     * @returns 命中的端口声明；宿主可以是当前层的块，也可以是当前层的子系统（取其导出端口），引用不可解析或宿主不在当前层时为 `null`。
     */
    function resolvePortData(ref: string, role: 'source' | 'target'): PortData | null {
      const sys = currentSystem.value
      if (!sys) return null
      const { owner, port } = splitPortRef(ref)
      if (!port) return null
      if (owner === systemPath(sys)) {
        const list = role === 'source' ? sys.system_inputs : sys.system_outputs
        const exposed = list.find((item) => item.name === port)
        if (exposed) {
          return specToPort({
            name: exposed.name,
            kind: role === 'source' ? 'input' : 'output',
            dim: exposed.dim,
            dtype: exposed.dtype,
            description: exposed.description,
            unit: exposed.unit,
            manifold: exposed.manifold,
            representation: exposed.representation,
            default_value: exposed.default_value,
          })
        }
      }
      const subsystem = sys.subsystems.find((item) => systemPath(item) === owner)
      if (subsystem) {
        const list = role === 'source' ? subsystem.system_outputs : subsystem.system_inputs
        const exposed = list.find((item) => item.name === port)
        if (exposed) {
          return specToPort({
            name: exposed.name,
            kind: role === 'source' ? 'output' : 'input',
            dim: exposed.dim,
            dtype: exposed.dtype,
            description: exposed.description,
            unit: exposed.unit,
            manifold: exposed.manifold,
            representation: exposed.representation,
            default_value: exposed.default_value,
          })
        }
      }
      const block = sys.blocks[owner]
      const spec = role === 'source' ? block?.outputs[port] : block?.inputs[port]
      return spec ? specToPort(spec) : null
    }

    /**
     * 选中连接或求导依赖两端的端口声明；各自解析不到时为 `null`，检视面板据此退回
     * 只显示端口名的简约卡片。
     */
    const endpointPortData = computed<{ source: PortData | null; target: PortData | null }>(() => {
      const entry = selectedConnection.value ?? selectedJacobian.value
      if (!entry) return { source: null, target: null }
      return {
        source: resolvePortData(entry.src, 'source'),
        target: resolvePortData(entry.dst, 'target'),
      }
    })

    /**
     * 当前选中项的求导请求：选中 Jacobian 块时取该块，选中它的虚拟依赖边时取
     * 该边回溯到的请求，两者都不是时为 `null`。
     */
    const selectedJacobianRequest = computed(
      () => selectedBlock.value?.jacobian ?? selectedJacobian.value?.request ?? null,
    )

    /** 悬停优先于选中，使鼠标划过侧栏时画布临时跟随。 */
    const activeNodeId = computed(() => hoveredNodeId.value ?? selectedNodeId.value)
    /** 悬停优先于选中的边。 */
    const activeEdgeId = computed(() => hoveredEdgeId.value ?? selectedEdgeId.value)

    /**
     * 由选中/悬停派生出的高亮集合：主高亮是当前那一项，集合内其余成员是它的关联
     * 节点与关联边（弱高亮）。侧栏与画布共用这一份结果，保证两个方向一致。
     */
    const highlight = computed<HighlightState>(() => {
      const nodes = new Set<string>()
      const edges = new Set<string>()
      let primaryNode: string | null = null
      let primaryEdge: string | null = null

      const nodeId = activeNodeId.value
      if (nodeId) {
        primaryNode = nodeId
        nodes.add(nodeId)
        for (const edge of currentEdges.value) {
          if (edge.source !== nodeId && edge.target !== nodeId) continue
          edges.add(edge.id)
          nodes.add(edge.source)
          nodes.add(edge.target)
        }
      }

      const edgeId = activeEdgeId.value
      if (edgeId) {
        const edge = currentEdges.value.find((item) => item.id === edgeId)
        if (edge) {
          primaryEdge = edge.id
          edges.add(edge.id)
          if (!primaryNode) {
            nodes.add(edge.source)
            nodes.add(edge.target)
          }
        }
      }

      return { nodes, edges, primaryNode, primaryEdge }
    })

    /** 整棵子系统树的候选路径，供面包屑自动补全。 */
    const pathOptions = computed<PathOption[]>(() =>
      system.value ? collectPathOptions(system.value) : [],
    )

    /** 面包屑的逐级入口：根系统是 level 0，下钻路径依次递增。 */
    const breadcrumbEntries = computed<BreadcrumbEntry[]>(() => {
      const rootPath = system.value ? systemPath(system.value) : ''
      const rootName = leafName(system.value?.name ?? 'System')
      return [
        { name: rootName, path: rootPath, level: 0, isLast: pathStack.value.length === 0 },
        ...pathStack.value.map((path: string, index: number) => ({
          name: leafName(path),
          path,
          level: index + 1,
          isLast: index === pathStack.value.length - 1,
        })),
      ]
    })

    /**
     * 正在查看的系统下的子系统路径，作为面包屑的优先候选：在根层列出根的子
     * 系统，下钻一层后列出该层的子系统，让"下一层可跳哪里"始终排在前面。
     */
    function currentLevelPaths(): string[] {
      const root = system.value
      if (!root) return []

      let current = root
      for (const path of pathStack.value) {
        const next = findSubsystem(current, path)
        if (!next) return []
        current = next
      }
      return (current.subsystems ?? []).map((sub: SystemData) => systemPath(sub))
    }

    /**
     * 面包屑候选项：空查询优先列出当前层级的兄弟子系统，非空查询按标签/路径前缀、
     * 叶子名前缀、首字母缩写、子串的优先级匹配整棵树。
     *
     * @param query 输入框中的原始文本。
     * @param limit 最多返回的候选数，默认 8。
     * @returns 排序后的候选路径。
     */
    function suggestPaths(query: string, limit = 8): PathOption[] {
      return rankPathOptions(pathOptions.value, query, currentLevelPaths()).slice(0, limit)
    }

    /**
     * 跳转到一条子系统路径：展开到它所在的父层，选中该子系统并清空悬停，
     * 由画布负责把选中的节点移入视口。
     *
     * @param path 用户输入的完整路径或叶子名；空白串与不存在的路径都不生效。
     * @returns 跳转成功时为 `true`。
     */
    function jumpToPath(path: string): boolean {
      const root = system.value
      if (!root) return false
      const chain = findPathChain(root, path)
      if (!chain) return false
      pathStack.value = chain.slice(0, -1)
      selectedNodeId.value = chain[chain.length - 1] ?? null
      selectedPortPath.value = null
      selectedEdgeId.value = null
      clearHover()
      return true
    }

    function locatePort(portPath: string): boolean {
      const root = system.value
      if (!root) return false
      const find = (
        sys: SystemData,
        stack: string[],
      ): { pathStack: string[]; nodeId: string } | null => {
        for (const port of sys.system_inputs)
          if (port.path === portPath) return { pathStack: stack, nodeId: `__in_${port.name}` }
        for (const port of sys.system_outputs)
          if (port.path === portPath) return { pathStack: stack, nodeId: `__out_${port.name}` }
        for (const [path, block] of Object.entries(sys.blocks)) {
          if (flattenPorts(block).some((port) => port.path === portPath))
            return { pathStack: stack, nodeId: path }
        }
        for (const subsystem of sys.subsystems) {
          const path = systemPath(subsystem)
          const found = find(subsystem, [...stack, path])
          if (found) return found
        }
        return null
      }
      const found = find(root, [])
      if (!found) return false
      pathStack.value = found.pathStack
      selectedEdgeId.value = null
      selectedNodeId.value = found.nodeId
      selectedPortPath.value = portPath
      clearHover()
      return true
    }

    /** 选中的块（当选中项是块路径时）。 */
    const selectedBlock = computed<BlockData | null>(() => {
      const sys = currentSystem.value
      if (!sys || !selectedNodeId.value) return null
      return sys.blocks[selectedNodeId.value] ?? null
    })

    /** 选中的系统级输入端口。 */
    const selectedExposedInput = computed(() => {
      const sys = currentSystem.value
      if (!sys || !selectedNodeId.value?.startsWith('__in_')) return null
      const name = selectedNodeId.value.slice(5)
      return sys.system_inputs.find((p) => p.name === name) ?? null
    })

    /** 选中的系统级输出端口。 */
    const selectedExposedOutput = computed(() => {
      const sys = currentSystem.value
      if (!sys || !selectedNodeId.value?.startsWith('__out_')) return null
      const name = selectedNodeId.value.slice(6)
      return sys.system_outputs.find((p) => p.name === name) ?? null
    })

    /** 面包屑：根系统名后依次追加已下钻的子系统名。 */
    const breadcrumb = computed(() => [
      leafName(system.value?.name ?? 'System'),
      ...pathStack.value.map((path: string) => leafName(path)),
    ])
    /** 选中的子系统（当选中项是子系统路径时）。 */
    const selectedSubsystem = computed<SystemData | null>(() => {
      const sys = currentSystem.value
      if (!sys || !selectedNodeId.value) return null
      return findSubsystem(sys, selectedNodeId.value)
    })

    /** 选中项的类别，供检视面板选择渲染分支。 */
    const selectedKind = computed<
      | 'block'
      | 'subsystem'
      | 'exposedInput'
      | 'exposedOutput'
      | 'connection'
      | 'jacobianEdge'
      | null
    >(() => {
      if (selectedConnection.value) return 'connection'
      if (selectedJacobian.value) return 'jacobianEdge'
      if (selectedBlock.value) return 'block'
      if (selectedSubsystem.value) return 'subsystem'
      if (selectedExposedInput.value) return 'exposedInput'
      if (selectedExposedOutput.value) return 'exposedOutput'
      return null
    })

    /** 选中项在 IR 中的路径（块为块路径，子系统为其系统路径，端口为其引用路径）。 */
    const selectedPath = computed<string | null>(() => {
      if (selectedBlock.value) return selectedNodeId.value
      if (selectedSubsystem.value) return systemPath(selectedSubsystem.value)
      return selectedExposedInput.value?.path ?? selectedExposedOutput.value?.path ?? null
    })

    /** 选中的块、子系统或端口本体，供检视面板读取详情。 */
    const selectedItem = computed<
      | BlockData
      | SystemData
      | typeof selectedExposedInput.value
      | typeof selectedExposedOutput.value
      | null
    >(() => {
      return (
        selectedBlock.value ??
        selectedSubsystem.value ??
        selectedExposedInput.value ??
        selectedExposedOutput.value ??
        null
      )
    })

    /**
     * 从 `/api/system` 拉取完整系统 IR，成功后清空选中项与下钻路径。
     *
     * @throws 请求失败时先写入 `error` 再把原始异常抛给调用方。
     */
    async function loadSystem(resourceId: string) {
      loading.value = true
      error.value = null
      try {
        const response = await fetch(`/api/models/${encodeURIComponent(resourceId)}`)
        if (!response.ok) throw new Error(`Model request failed: ${response.status}`)
        const snapshot = (await response.json()) as {
          system: SystemData
          identity: string
          manifestPath: string
          resourceId: string
        }
        system.value = snapshot.system
        selectedNodeId.value = null
        selectedEdgeId.value = null
        clearHover()
        pathStack.value = []
        return snapshot
      } catch (cause) {
        error.value = cause instanceof Error ? cause.message : 'Failed to load system'
        throw cause
      } finally {
        loading.value = false
      }
    }

    /**
     * 选中或取消选中一个节点；选中节点会清掉边选中，使两者互斥。
     *
     * @param id 节点 id，传 `null` 表示清空选中。
     */
    function selectNode(id: string | null) {
      selectedPortPath.value = null
      selectedNodeId.value = id
      if (id !== null) selectedEdgeId.value = null
    }

    /**
     * 选中或取消选中一条画布边（真实连接 `e_<下标>` 或 Jacobian 虚拟边 `jac_<序号>`）；
     * 选中边会清掉节点选中，使两者互斥。
     *
     * @param id 边 id，传 `null` 表示清空选中。
     */
    function selectEdge(id: string | null) {
      selectedEdgeId.value = id
      if (id !== null) selectedNodeId.value = null
    }

    /**
     * 悬停一个节点；悬停是临时高亮，会在鼠标移开时由 `clearHover` 清除。
     *
     * @param id 节点 id，传 `null` 清除。
     */
    function hoverNode(id: string | null) {
      hoveredNodeId.value = id
    }

    /**
     * 悬停一条边；悬停是临时高亮。
     *
     * @param id 边 id，传 `null` 清除。
     */
    function hoverEdge(id: string | null) {
      hoveredEdgeId.value = id
    }

    /** 清除全部悬停态。 */
    function clearHover() {
      hoveredNodeId.value = null
      hoveredEdgeId.value = null
    }

    /**
     * 切换表达式节点是否展开为完整块节点。
     *
     * @param value `true` 展开，`false` 折叠为表达式节点。
     */
    function setShowExpressionNodes(value: boolean) {
      showExpressionNodes.value = value
    }

    /**
     * 进入一个子系统（按名称或 IR 路径匹配），并清空当前选中项。
     *
     * @param idOrName 子系统名或其 IR 路径；未匹配到时不做任何事。
     */
    function enterSubsystem(idOrName: string) {
      const sys = currentSystem.value
      const subsystem = sys ? findSubsystem(sys, idOrName) : null
      if (!subsystem) return
      pathStack.value = [...pathStack.value, systemPath(subsystem)]
      selectedNodeId.value = null
      selectedPortPath.value = null
      selectedEdgeId.value = null
      clearHover()
    }

    /**
     * 下钻/回退到指定层级。
     *
     * @param level 目标层级，`0` 表示回到根系统；负值按 `0` 处理。
     */
    function navigateToLevel(level: number) {
      pathStack.value = pathStack.value.slice(0, Math.max(0, level))
      selectedNodeId.value = null
      selectedEdgeId.value = null
      clearHover()
    }

    /** 清空已加载的系统、选中项、悬停态、错误信息与下钻路径。 */
    function reset() {
      system.value = null
      selectedNodeId.value = null
      selectedEdgeId.value = null
      clearHover()
      error.value = null
      pathStack.value = []
    }

    return {
      system,
      loading,
      error,
      selectedNodeId,
      selectedEdgeId,
      hoveredNodeId,
      hoveredEdgeId,
      showExpressionNodes,
      currentSystem,
      currentSystemPath,
      currentNodes,
      currentEdges,
      connectionEntries,
      jacobianEntries,
      selectedBlock,
      selectedExposedInput,
      selectedExposedOutput,
      selectedConnection,
      selectedJacobian,
      selectedJacobianRequest,
      endpointPortData,
      selectedKind,
      selectedPath,
      selectedItem,
      activeNodeId,
      activeEdgeId,
      highlight,
      pathOptions,
      breadcrumbEntries,
      pathStack,
      breadcrumb,
      selectedSubsystem,
      setShowExpressionNodes,
      enterSubsystem,
      navigateToLevel,
      suggestPaths,
      jumpToPath,
      locatePort,
      selectedPortPath,
      loadSystem,
      selectNode,
      selectEdge,
      hoverNode,
      hoverEdge,
      clearHover,
      reset,
    }
  })()
}
