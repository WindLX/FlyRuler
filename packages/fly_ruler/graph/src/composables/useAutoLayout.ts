// 模块职责：用 dagre 计算语义节点的从左到右布局，把系统级输入输出节点排成左右
// 两列，纵向靠近实际连接端口，仅在重叠时分开，并重排端口顺序以减少连线交叉。
//
// 尺寸先按组件结构估算，再允许调用方传入由真实 DOM 测量得到的覆盖值（`overrides`）：
// 估算用于第一次布局，测量值用于随后的一次校正重排，二者共同保证节点既不被裁切
// 也不互相遮盖。

import dagre from 'dagre'
import type { GraphEdge, GraphNode, PortData } from '@/types'

// 布局尺寸常量，单位为像素。节点标题区高度与每个端口行的高度按组件实际渲染估算，
// 端口行取 `text-[11px]` 行盒加 `py-0.5` 的实测值上界。
const NODE_WIDTH = 200
const EXPRESSION_NODE_WIDTH = 88
const EXPOSED_NODE_WIDTH = 160
const EXPOSED_NODE_HEIGHT = 36
const EXPRESSION_NODE_HEIGHT = 30
const NODE_HEADER_HEIGHT = 58
const SUBSYSTEM_STATS_HEIGHT = 20
const NODE_HEIGHT_PER_PORT = 22
const SEMANTIC_NODE_SEP = 90
const SEMANTIC_RANK_SEP = 120
const IO_COLUMN_GAP = 120
const IO_NODE_GAP = 10

/** 单个节点的真实尺寸覆盖值；两个字段都可缺省，缺省时退回估算值。 */
export interface NodeSizeOverride {
  /** 由 DOM 测量得到的节点宽度。 */
  width?: number
  /** 由 DOM 测量得到的节点高度。 */
  height?: number
}

/** 以节点 id 为键的尺寸覆盖表。 */
export type NodeSizeOverrides = Record<string, NodeSizeOverride>

/**
 * 过滤掉无效的测量值。
 *
 * @param value 候选尺寸。
 * @returns 正整数尺寸，无效时为 `null`。
 */
function positiveSize(value: number | undefined): number | null {
  return typeof value === 'number' && Number.isFinite(value) && value > 0 ? Math.round(value) : null
}

/**
 * 估算一个节点的布局尺寸：块与子系统按标题区加端口行数推导，表达式节点按最大
 * 端口数推导，系统级输入输出按固定胶囊尺寸推导。
 *
 * @param node 画布节点。
 * @returns 估算的宽高，单位为像素。
 */
export function estimateNodeSize(node: GraphNode): { width: number; height: number } {
  if (node.type === 'expression') {
    const inputCount = node.data.ports?.filter((port) => port.kind === 'input').length ?? 0
    const outputCount = node.data.ports?.filter((port) => port.kind === 'output').length ?? 0
    return {
      width: EXPRESSION_NODE_WIDTH,
      height: Math.max(EXPRESSION_NODE_HEIGHT, 16 + Math.max(inputCount, outputCount) * 9),
    }
  }
  if (node.type === 'exposedInput' || node.type === 'exposedOutput') {
    return { width: EXPOSED_NODE_WIDTH, height: EXPOSED_NODE_HEIGHT }
  }

  // 子系统节点在标题区里多渲染一行规模统计，因此基线更高。
  const headerHeight =
    node.type === 'subsystem' ? NODE_HEADER_HEIGHT + SUBSYSTEM_STATS_HEIGHT : NODE_HEADER_HEIGHT
  const portCount = node.data.ports?.length ?? 0
  return {
    width: NODE_WIDTH,
    height: Math.max(72, headerHeight + portCount * NODE_HEIGHT_PER_PORT),
  }
}

function nodeHeight(node: GraphNode, overrides: NodeSizeOverrides): number {
  return positiveSize(overrides[node.id]?.height) ?? estimateNodeSize(node).height
}

function nodeWidth(node: GraphNode, overrides: NodeSizeOverrides): number {
  return positiveSize(overrides[node.id]?.width) ?? estimateNodeSize(node).width
}

function cloneNode(node: GraphNode): GraphNode {
  return {
    ...node,
    position: { ...node.position },
    data: {
      ...node.data,
      ports: node.data.ports?.map((port) => ({ ...port })) ?? [],
    },
  }
}

/**
 * 在每个节点内部重排输入输出端口的顺序，使它们的纵向次序与对端节点的纵向次序
 * 一致；对齐已连接的 handle 后能显著减少连线交叉。状态、离散状态与参数保持原有
 * 相对顺序。
 *
 * @param nodes 已完成初步布局的节点。
 * @param edges 画布上的连接。
 * @param positions 节点中心坐标，用于按对端高度排序。
 * @returns 端口顺序被重排后的新节点数组。
 */
function reorderPorts(
  nodes: GraphNode[],
  edges: GraphEdge[],
  positions: Map<string, { y: number }>,
): GraphNode[] {
  // Build an adjacency index: which node-ids connect to which handles
  const inputTargets = new Map<string, Map<string, number[]>>() // nodeId -> handle -> srcY
  const outputTargets = new Map<string, Map<string, number[]>>() // nodeId -> handle -> dstY

  for (const edge of edges) {
    const srcPos = positions.get(edge.source)
    const dstPos = positions.get(edge.target)
    if (!srcPos || !dstPos) continue

    if (edge.targetHandle) {
      const map = inputTargets.get(edge.target) ?? new Map()
      map.set(edge.targetHandle, [...(map.get(edge.targetHandle) ?? []), srcPos.y])
      inputTargets.set(edge.target, map)
    }
    if (edge.sourceHandle) {
      const map = outputTargets.get(edge.source) ?? new Map()
      map.set(edge.sourceHandle, [...(map.get(edge.sourceHandle) ?? []), dstPos.y])
      outputTargets.set(edge.source, map)
    }
  }

  return nodes.map((node) => {
    const ports = node.data.ports
    if (!ports || ports.length === 0) return node

    const inMap = inputTargets.get(node.id)
    const outMap = outputTargets.get(node.id)

    if (!inMap && !outMap) return node

    // Sort: connected ports first (ordered by target y), then unconnected ports.
    // States / discrete_states / params stay in their original relative order.
    const connectedInputs: PortData[] = []
    const unconnectedInputs: PortData[] = []
    const connectedOutputs: PortData[] = []
    const unconnectedOutputs: PortData[] = []
    const others: PortData[] = []

    for (const port of ports) {
      if (port.kind === 'input') {
        if (inMap?.has(port.name)) connectedInputs.push(port)
        else unconnectedInputs.push(port)
      } else if (port.kind === 'output') {
        if (outMap?.has(port.name)) connectedOutputs.push(port)
        else unconnectedOutputs.push(port)
      } else {
        others.push(port)
      }
    }

    connectedInputs.sort(
      (a, b) => (median(inMap!.get(a.name) ?? []) ?? 0) - (median(inMap!.get(b.name) ?? []) ?? 0),
    )
    connectedOutputs.sort(
      (a, b) => (median(outMap!.get(a.name) ?? []) ?? 0) - (median(outMap!.get(b.name) ?? []) ?? 0),
    )

    return {
      ...node,
      data: {
        ...node.data,
        ports: [
          ...connectedInputs,
          ...unconnectedInputs,
          ...connectedOutputs,
          ...unconnectedOutputs,
          ...others,
        ],
      },
    }
  })
}

function median(values: number[]): number | null {
  if (values.length === 0) return null
  const sorted = [...values].sort((a, b) => a - b)
  const mid = Math.floor(sorted.length / 2)
  if (sorted.length % 2 === 1) return sorted[mid]
  return (sorted[mid - 1] + sorted[mid]) / 2
}

/** 连接端口的纵坐标：普通节点按行估算，紧凑节点使用组件的等分 handle 位置。 */
function handleY(
  node: GraphNode,
  handle: string | undefined,
  direction: 'input' | 'output',
  overrides: NodeSizeOverrides,
): number {
  const height = nodeHeight(node, overrides)
  const ports = node.data.ports.filter((port) => port.kind === direction)
  const index = ports.findIndex((port) => port.name === handle)
  if (index < 0 || node.type === 'exposedInput' || node.type === 'exposedOutput') {
    return node.position.y + height / 2
  }
  if (node.type === 'expression') {
    return node.position.y + (height * (index + 1)) / (ports.length + 1)
  }
  const header = NODE_HEADER_HEIGHT + (node.type === 'subsystem' ? SUBSYSTEM_STATS_HEIGHT : 0)
  const row =
    index +
    (direction === 'output' ? node.data.ports.filter((port) => port.kind === 'input').length : 0)
  const estimatedY = header + (row + 0.5) * NODE_HEIGHT_PER_PORT
  return node.position.y + (estimatedY * height) / estimateNodeSize(node).height
}

/**
 * 把系统端口靠近对端 handle 的中位高度；只有冲突节点才让位。
 * 将最小间距减去后用相邻违反合并（PAV）求单调位置，等价于最小化节点偏移平方和，
 * 同时满足高度和 IO_NODE_GAP 约束；没有重叠的目标高度保持不变。
 */
function placeIoColumn(
  nodes: GraphNode[],
  edges: GraphEdge[],
  peers: Map<string, GraphNode>,
  kind: 'exposedInput' | 'exposedOutput',
  x: number,
  centerY: number,
  overrides: NodeSizeOverrides,
): GraphNode[] {
  const scored = nodes.map((node, index) => {
    const adjacent = edges.filter((edge) =>
      kind === 'exposedInput' ? edge.source === node.id : edge.target === node.id,
    )
    const connectedY = adjacent.flatMap((edge) => {
      const peer = peers.get(kind === 'exposedInput' ? edge.target : edge.source)
      return peer
        ? [
            handleY(
              peer,
              kind === 'exposedInput' ? edge.targetHandle : edge.sourceHandle,
              kind === 'exposedInput' ? 'input' : 'output',
              overrides,
            ),
          ]
        : []
    })
    return { node, index, score: median(connectedY) }
  })
  scored.sort((a, b) => (a.score ?? centerY) - (b.score ?? centerY) || a.index - b.index)

  // 相邻节点需要的累计最小间距，使 z_i = top_i - offset_i 只需满足单调性。
  let offset = 0
  const offsets: number[] = []
  const groups: { start: number; count: number; sum: number }[] = []
  scored.forEach(({ node, score }, index) => {
    offsets.push(offset)
    const top = (score ?? centerY) - nodeHeight(node, overrides) / 2
    groups.push({ start: index, count: 1, sum: top - offset })
    while (groups.length > 1) {
      const last = groups[groups.length - 1]!
      const previous = groups[groups.length - 2]!
      if (previous.sum / previous.count <= last.sum / last.count) break
      previous.sum += last.sum
      previous.count += last.count
      groups.pop()
    }
    offset += nodeHeight(node, overrides) + IO_NODE_GAP
  })
  const placed: GraphNode[] = []
  for (const group of groups) {
    const base = group.sum / group.count
    for (let index = group.start; index < group.start + group.count; index++) {
      placed.push({ ...scored[index]!.node, position: { x, y: base + offsets[index]! } })
    }
  }
  return placed
}

/**
 * 为一张系统图计算自动布局：语义节点交给 dagre 按 `rankdir: 'LR'` 排列，系统级
 * 输入与输出各排成一列贴在语义区域左右两侧，纵向追随连接端口而非统一间距。
 *
 * 输入节点不会被就地修改，返回值是深拷贝后的新数组，端口顺序沿用调用方给出的
 * 相对顺序（未做重排时）。
 *
 * @param nodes 当前层级的节点，包含 block、expression、subsystem 与 exposed 端口节点。
 * @param edges 当前层级的连接。
 * @param overrides 由真实 DOM 测量得到的尺寸覆盖表；缺省时全部按估算尺寸布局。
 * @returns 带 `position` 的新节点数组。
 */
export function autoLayout(
  nodes: GraphNode[],
  edges: GraphEdge[],
  overrides: NodeSizeOverrides = {},
): GraphNode[] {
  const clonedNodes = nodes.map(cloneNode)
  const semanticNodes = clonedNodes.filter(
    (node) => node.type !== 'exposedInput' && node.type !== 'exposedOutput',
  )
  const inputNodes = clonedNodes.filter((node) => node.type === 'exposedInput')
  const outputNodes = clonedNodes.filter((node) => node.type === 'exposedOutput')

  const g = new dagre.graphlib.Graph()
  g.setGraph({
    rankdir: 'LR',
    nodesep: SEMANTIC_NODE_SEP,
    ranksep: SEMANTIC_RANK_SEP,
    marginx: 20,
    marginy: 20,
  })
  g.setDefaultEdgeLabel(() => ({}))

  for (const node of semanticNodes) {
    g.setNode(node.id, { width: nodeWidth(node, overrides), height: nodeHeight(node, overrides) })
  }

  // dagre 使用插入顺序打破同高度分支的平局；固定顺序避免仅重排连接数组就改变布局。
  const layoutEdges = [...edges].sort(
    (a, b) => a.source.localeCompare(b.source) || a.target.localeCompare(b.target),
  )
  for (const edge of layoutEdges) {
    if (g.hasNode(edge.source) && g.hasNode(edge.target)) {
      g.setEdge(edge.source, edge.target)
    }
  }

  if (semanticNodes.length > 0) {
    dagre.layout(g)
  }

  const laidOutSemanticNodes = semanticNodes.map((node) => {
    const pos = g.node(node.id)
    if (!pos) return node
    return {
      ...node,
      position: {
        x: pos.x - nodeWidth(node, overrides) / 2,
        y: pos.y - nodeHeight(node, overrides) / 2,
      },
    }
  })

  const positions = new Map<string, { x: number; y: number }>()
  for (const node of laidOutSemanticNodes) {
    positions.set(node.id, {
      x: node.position.x + nodeWidth(node, overrides) / 2,
      y: node.position.y + nodeHeight(node, overrides) / 2,
    })
  }

  const semanticBounds =
    laidOutSemanticNodes.length > 0
      ? laidOutSemanticNodes.reduce(
          (bounds, node) => ({
            minX: Math.min(bounds.minX, node.position.x),
            maxX: Math.max(bounds.maxX, node.position.x + nodeWidth(node, overrides)),
            minY: Math.min(bounds.minY, node.position.y),
            maxY: Math.max(bounds.maxY, node.position.y + nodeHeight(node, overrides)),
          }),
          {
            minX: Number.POSITIVE_INFINITY,
            maxX: Number.NEGATIVE_INFINITY,
            minY: Number.POSITIVE_INFINITY,
            maxY: Number.NEGATIVE_INFINITY,
          },
        )
      : {
          minX: 0,
          maxX: NODE_WIDTH,
          minY: 0,
          maxY: NODE_HEADER_HEIGHT,
        }

  const semanticCenterY = (semanticBounds.minY + semanticBounds.maxY) / 2

  const inputColumnWidth = inputNodes.reduce(
    (max, node) => Math.max(max, nodeWidth(node, overrides)),
    0,
  )

  const laidOutInputNodes = placeIoColumn(
    inputNodes,
    edges,
    new Map(laidOutSemanticNodes.map((node) => [node.id, node])),
    'exposedInput',
    semanticBounds.minX - IO_COLUMN_GAP - inputColumnWidth,
    semanticCenterY,
    overrides,
  )
  const laidOutOutputNodes = placeIoColumn(
    outputNodes,
    edges,
    new Map([...laidOutSemanticNodes, ...laidOutInputNodes].map((node) => [node.id, node])),
    'exposedOutput',
    semanticBounds.maxX + IO_COLUMN_GAP,
    semanticCenterY,
    overrides,
  )

  const allNodes = [...laidOutSemanticNodes, ...laidOutInputNodes, ...laidOutOutputNodes]

  for (const node of allNodes) {
    positions.set(node.id, {
      x: node.position.x + nodeWidth(node, overrides) / 2,
      y: node.position.y + nodeHeight(node, overrides) / 2,
    })
  }

  const reordered = reorderPorts(allNodes, edges, positions)
  const peers = new Map(reordered.map((node) => [node.id, node]))
  // 端口顺序调整后再对齐一次，让系统端口追随最终的 handle 行而非旧行。
  const inputs = placeIoColumn(
    reordered.filter((node) => node.type === 'exposedInput'),
    edges,
    peers,
    'exposedInput',
    semanticBounds.minX - IO_COLUMN_GAP - inputColumnWidth,
    semanticCenterY,
    overrides,
  )
  for (const node of inputs) peers.set(node.id, node)
  const outputs = placeIoColumn(
    reordered.filter((node) => node.type === 'exposedOutput'),
    edges,
    peers,
    'exposedOutput',
    semanticBounds.maxX + IO_COLUMN_GAP,
    semanticCenterY,
    overrides,
  )
  return [
    ...reordered.filter((node) => node.type !== 'exposedInput' && node.type !== 'exposedOutput'),
    ...inputs,
    ...outputs,
  ]
}
