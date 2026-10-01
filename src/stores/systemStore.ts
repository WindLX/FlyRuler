import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import { getSystem } from '@/api/client'
import type { BlockData, GraphEdge, GraphNode, PortData, PortKind, SystemData } from '@/types'
import { leafName, syntheticLeafName } from '@/utils/path'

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

function flattenPorts(block: BlockData): PortData[] {
  const ports: PortData[] = []
  for (const s of Object.values(block.inputs ?? {})) ports.push(specToPort(s))
  for (const s of Object.values(block.outputs ?? {})) ports.push(specToPort(s))
  for (const s of Object.values(block.states ?? {})) ports.push(specToPort(s))
  for (const s of Object.values(block.discrete_states ?? {})) ports.push(specToPort(s))
  for (const s of Object.values(block.params ?? {})) ports.push(specToPort(s))
  return ports
}

function splitPortRef(path: string): { owner: string; port: string } {
  const idx = path.lastIndexOf('::')
  if (idx < 0) return { owner: path, port: '' }
  return { owner: path.slice(0, idx), port: path.slice(idx + 2) }
}

function isSyntheticPath(path: string): boolean {
  return path.includes('._expr_') || path.includes('::_expr_')
}

function blockSemanticKind(
  path: string,
  block: BlockData,
): 'block' | 'expr' | 'effect' | 'jacobian' {
  if (block.type_id === 'Jacobian' && block.jacobian !== undefined) return 'jacobian'
  if (block.type_id === 'Effect') return 'effect'
  if (block.type_id === 'Expr' || isSyntheticPath(path)) return 'expr'
  return 'block'
}

function isDevMode(): boolean {
  const meta = import.meta as ImportMeta & { env?: { DEV?: boolean } }
  return meta.env?.DEV === true
}

function systemPath(sys: SystemData): string {
  const firstInput = sys.system_inputs[0]?.path
  if (firstInput) return splitPortRef(firstInput).owner
  const firstOutput = sys.system_outputs[0]?.path
  if (firstOutput) return splitPortRef(firstOutput).owner
  return sys.name
}

function findSubsystem(parent: SystemData, idOrName: string): SystemData | null {
  return (
    parent.subsystems.find(
      (subsystem) => subsystem.name === idOrName || systemPath(subsystem) === idOrName,
    ) ?? null
  )
}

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

export const useSystemStore = defineStore('system', () => {
  const system = ref<SystemData | null>(null)
  const loading = ref(false)
  const error = ref<string | null>(null)
  const selectedNodeId = ref<string | null>(null)
  const pathStack = ref<string[]>([])
  const showExpressionNodes = ref(false)

  const currentSystem = computed<SystemData | null>(() => {
    let current = system.value
    for (const path of pathStack.value) {
      if (!current) return null
      current = findSubsystem(current, path)
    }
    return current
  })

  const currentSystemPath = computed(() => {
    const sys = currentSystem.value
    return sys ? systemPath(sys) : ''
  })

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

  const selectedBlock = computed<BlockData | null>(() => {
    const sys = currentSystem.value
    if (!sys || !selectedNodeId.value) return null
    return sys.blocks[selectedNodeId.value] ?? null
  })

  const selectedExposedInput = computed(() => {
    const sys = currentSystem.value
    if (!sys || !selectedNodeId.value?.startsWith('__in_')) return null
    const name = selectedNodeId.value.slice(5)
    return sys.system_inputs.find((p) => p.name === name) ?? null
  })

  const selectedExposedOutput = computed(() => {
    const sys = currentSystem.value
    if (!sys || !selectedNodeId.value?.startsWith('__out_')) return null
    const name = selectedNodeId.value.slice(6)
    return sys.system_outputs.find((p) => p.name === name) ?? null
  })

  const breadcrumb = computed(() => [
    leafName(system.value?.name ?? 'System'),
    ...pathStack.value.map((path: string) => leafName(path)),
  ])
  const selectedSubsystem = computed<SystemData | null>(() => {
    const sys = currentSystem.value
    if (!sys || !selectedNodeId.value) return null
    return findSubsystem(sys, selectedNodeId.value)
  })

  const selectedKind = computed<'block' | 'subsystem' | 'exposedInput' | 'exposedOutput' | null>(
    () => {
      if (selectedBlock.value) return 'block'
      if (selectedSubsystem.value) return 'subsystem'
      if (selectedExposedInput.value) return 'exposedInput'
      if (selectedExposedOutput.value) return 'exposedOutput'
      return null
    },
  )

  const selectedPath = computed<string | null>(() => {
    if (selectedBlock.value) return selectedNodeId.value
    if (selectedSubsystem.value) return systemPath(selectedSubsystem.value)
    return selectedExposedInput.value?.path ?? selectedExposedOutput.value?.path ?? null
  })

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

  function selectNode(id: string | null) {
    selectedNodeId.value = id
  }

  function setShowExpressionNodes(value: boolean) {
    showExpressionNodes.value = value
  }

  function enterSubsystem(idOrName: string) {
    const sys = currentSystem.value
    const subsystem = sys ? findSubsystem(sys, idOrName) : null
    if (!subsystem) return
    pathStack.value = [...pathStack.value, systemPath(subsystem)]
    selectedNodeId.value = null
  }

  function navigateToLevel(level: number) {
    pathStack.value = pathStack.value.slice(0, Math.max(0, level))
    selectedNodeId.value = null
  }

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
