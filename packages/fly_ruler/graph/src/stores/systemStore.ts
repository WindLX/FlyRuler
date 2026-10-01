// 模块职责：把后端返回的系统 IR 转成画布视图模型（节点、边、选中项），并维护
// 子系统下钻路径、表达式节点开关与加载状态。

import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import { getSystem } from '@/api/client'
import type { BlockData, GraphEdge, GraphNode, PortData, PortKind, SystemData } from '@/types'
import { leafName, syntheticLeafName } from '@/utils/path'

/**
 * 把一个端口规格（IR 中的 input/output/state/param 条目）转成视图用的 `PortData`。
 *
 * @param spec 后端 IR 中的端口规格。
 * @returns 画布端口视图模型，`manifold`、`representation`、`default_value` 按原样透传。
 */
function specToPort(spec: {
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
export const useSystemStore = defineStore('system', () => {
  /** 完整系统 IR，加载完成前为 `null`。 */
  const system = ref<SystemData | null>(null)
  /** 是否正在请求 `/api/system`。 */
  const loading = ref(false)
  /** 加载失败信息，成功时为 `null`。 */
  const error = ref<string | null>(null)
  /** 当前选中的节点 id（块路径、子系统路径或 `__in_`/`__out_` 前缀）。 */
  const selectedNodeId = ref<string | null>(null)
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
  const selectedKind = computed<'block' | 'subsystem' | 'exposedInput' | 'exposedOutput' | null>(
    () => {
      if (selectedBlock.value) return 'block'
      if (selectedSubsystem.value) return 'subsystem'
      if (selectedExposedInput.value) return 'exposedInput'
      if (selectedExposedOutput.value) return 'exposedOutput'
      return null
    },
  )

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
  async function loadSystem() {
    loading.value = true
    error.value = null
    try {
      system.value = await getSystem()
      selectedNodeId.value = null
      pathStack.value = []
    } catch (cause) {
      error.value = cause instanceof Error ? cause.message : 'Failed to load system'
      throw cause
    } finally {
      loading.value = false
    }
  }

  /**
   * 选中或取消选中一个节点。
   *
   * @param id 节点 id，传 `null` 表示清空选中。
   */
  function selectNode(id: string | null) {
    selectedNodeId.value = id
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
  }

  /**
   * 下钻/回退到指定层级。
   *
   * @param level 目标层级，`0` 表示回到根系统；负值按 `0` 处理。
   */
  function navigateToLevel(level: number) {
    pathStack.value = pathStack.value.slice(0, Math.max(0, level))
    selectedNodeId.value = null
  }

  /** 清空已加载的系统、选中项、错误信息与下钻路径。 */
  function reset() {
    system.value = null
    selectedNodeId.value = null
    error.value = null
    pathStack.value = []
  }

  return {
    system,
    loading,
    error,
    selectedNodeId,
    showExpressionNodes,
    currentSystem,
    currentSystemPath,
    currentNodes,
    currentEdges,
    selectedBlock,
    selectedExposedInput,
    selectedExposedOutput,
    selectedKind,
    selectedPath,
    selectedItem,
    pathStack,
    breadcrumb,
    selectedSubsystem,
    setShowExpressionNodes,
    enterSubsystem,
    navigateToLevel,
    loadSystem,
    selectNode,
    reset,
  }
})
