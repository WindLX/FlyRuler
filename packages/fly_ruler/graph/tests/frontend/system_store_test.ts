import { assert, test } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'
import { useSystemStore } from '../../src/stores/systemStore.ts'
import type {
  BlockData,
  BreadcrumbEntry,
  ConnectionEntry,
  GraphEdge,
  GraphNode,
  JacobianEntry,
  PathOption,
  PortDecl,
  PortIr,
  SystemData,
} from '../../src/types/index.ts'

function portDecl(path: string, name: string, kind: PortDecl['kind']): PortDecl {
  return {
    name,
    path,
    kind,
    dim: [1],
    dtype: 'Float',
    description: '',
    unit: '',
  }
}

function portIr(path: string, name: string): PortIr {
  return {
    name,
    path,
    dim: [1],
    dtype: 'Float',
    description: '',
    unit: '',
  }
}

function block(path: string, inputs: string[], outputs: string[]): BlockData {
  return {
    key: path,
    type_id: 'test',
    config: {},
    inputs: Object.fromEntries(
      inputs.map((name) => [name, portDecl(`${path}::${name}`, name, 'input')]),
    ),
    outputs: Object.fromEntries(
      outputs.map((name) => [name, portDecl(`${path}::${name}`, name, 'output')]),
    ),
    states: {},
    discrete_states: {},
    params: {},
    output_exprs: {},
    dynamics: {},
    next_step: {},
    constraints: {},
    effects: {},
  }
}

function sampleSystem(): SystemData {
  const plant = block('Root.plant', ['u'], ['y'])
  plant.states.rotation_matrix = {
    ...portDecl('Root.plant::rotation_matrix', 'rotation_matrix', 'state'),
    dim: [3, 3],
    manifold: 'SO3',
    representation: 'RotationMatrix',
  }
  return {
    schema: 'fly-ruler.system-ir',
    name: 'Root',
    blocks: {
      'Root._expr_sum': block('Root._expr_sum', ['a'], ['y']),
      'Root.plant': plant,
    },
    connections: [
      { src: 'Root::u', dst: 'Root._expr_sum::a' },
      { src: 'Root._expr_sum::y', dst: 'Root.plant::u' },
      { src: 'Root.plant::y', dst: 'Root::y' },
    ],
    system_inputs: [portIr('Root::u', 'u')],
    system_outputs: [portIr('Root::y', 'y')],
    resources: {},
    subsystems: [],
  }
}

test('systemStore renders expression nodes as mini nodes by default', () => {
  setActivePinia(createPinia())
  const store = useSystemStore()
  store.system = sampleSystem()
  const nodes: GraphNode[] = store.currentNodes
  const edges: GraphEdge[] = store.currentEdges

  const expression = nodes.find((node) => node.id === 'Root._expr_sum')

  assert.isOk(expression)
  assert.deepEqual(expression.type, 'expression')
  assert.deepEqual(expression.data.name, 'sum')
  assert.deepEqual(expression.data.path, 'Root._expr_sum')
  assert.deepEqual(expression.data.semanticKind, 'expr')
  assert.deepEqual(expression.data.synthetic, true)
  assert.isOk(edges.some((edge) => edge.source === '__in_u' && edge.target === 'Root._expr_sum'))
  assert.isOk(
    edges.some((edge) => edge.source === 'Root._expr_sum' && edge.target === 'Root.plant'),
  )
})

test('systemStore preserves SO3 storage representation', () => {
  setActivePinia(createPinia())
  const store = useSystemStore()
  store.system = sampleSystem()

  const nodes: GraphNode[] = store.currentNodes
  const plant = nodes.find((node) => node.id === 'Root.plant')
  const rotationMatrix = plant?.data.ports.find((port) => port.name === 'rotation_matrix')

  assert.isOk(rotationMatrix)
  assert.deepEqual(rotationMatrix.manifold, 'SO3')
  assert.deepEqual(rotationMatrix.representation, 'RotationMatrix')
})

test('systemStore renders Jacobian requests as compact JAC nodes with dependencies', () => {
  setActivePinia(createPinia())
  const store = useSystemStore()
  const system = sampleSystem()
  const jacobian = block('Root.effectiveness', [], ['value'])
  jacobian.type_id = 'Jacobian'
  jacobian.jacobian = {
    name: 'effectiveness',
    scope_path: 'Root',
    block_path: 'Root.effectiveness',
    result_path: 'Root.effectiveness::value',
    output_path: 'Root.plant::y',
    wrt_path: 'Root.plant::u',
    output_dim: [1],
    wrt_dim: [1],
    output_manifold: 'Euclidean',
    wrt_manifold: 'Euclidean',
  }
  system.blocks['Root.effectiveness'] = jacobian
  store.system = system

  const nodes: GraphNode[] = store.currentNodes
  const edges: GraphEdge[] = store.currentEdges
  const node = nodes.find((item) => item.id === 'Root.effectiveness')
  assert.isOk(node)
  assert.deepEqual(node.type, 'expression')
  assert.deepEqual(node.data.name, 'effectiveness')
  assert.deepEqual(node.data.path, 'Root.effectiveness')
  assert.deepEqual(node.data.semanticKind, 'jacobian')
  assert.deepEqual(node.data.ports.filter((port) => port.kind === 'input').length, 2)
  assert.isOk(
    edges.some(
      (edge) =>
        edge.source === 'Root.plant' &&
        edge.target === 'Root.effectiveness' &&
        edge.targetHandle === 'output',
    ),
  )
  assert.isOk(
    edges.some(
      (edge) =>
        edge.source === 'Root._expr_sum' &&
        edge.target === 'Root.effectiveness' &&
        edge.targetHandle === 'wrt',
    ),
  )
})

test('systemStore distinguishes compact Effect nodes from Expr nodes', () => {
  setActivePinia(createPinia())
  const store = useSystemStore()
  const system = sampleSystem()
  const effect = block('Root._expr_effect_estimated_energy_height_63', ['value'], ['result'])
  effect.type_id = 'Effect'
  system.blocks['Root._expr_effect_estimated_energy_height_63'] = effect
  store.system = system

  const node = store.currentNodes.find(
    (item: GraphNode) => item.id === 'Root._expr_effect_estimated_energy_height_63',
  )

  assert.isOk(node)
  assert.deepEqual(node.type, 'expression')
  assert.deepEqual(node.data.name, 'estimated_energy_height_63')
  assert.deepEqual(node.data.semanticKind, 'effect')

  store.setShowExpressionNodes(true)
  const expanded = store.currentNodes.find((item: GraphNode) => item.id === node.id)
  assert.isOk(expanded)
  assert.deepEqual(expanded.type, 'block')
  assert.deepEqual(expanded.data.semanticKind, 'effect')
})

test('systemStore breadcrumbs use leaf names while preserving navigation paths', () => {
  setActivePinia(createPinia())
  const store = useSystemStore()
  const inner = sampleSystem()
  inner.name = 'inner_loop'
  inner.system_inputs = [portIr('Root.inner_loop::u', 'u')]
  inner.system_outputs = [portIr('Root.inner_loop::y', 'y')]
  const nested = sampleSystem()
  nested.name = 'inner_loop'
  nested.system_inputs = [portIr('Root.inner_loop.inner_loop::u', 'u')]
  nested.system_outputs = [portIr('Root.inner_loop.inner_loop::y', 'y')]
  inner.subsystems = [nested]
  const root = sampleSystem()
  root.subsystems = [inner]
  store.system = root

  store.enterSubsystem('Root.inner_loop')
  store.enterSubsystem('Root.inner_loop.inner_loop')

  assert.deepEqual(store.pathStack, ['Root.inner_loop', 'Root.inner_loop.inner_loop'])
  assert.deepEqual(store.breadcrumb, ['Root', 'inner_loop', 'inner_loop'])
})

test('systemStore can expand expression nodes for low-level graph debugging', () => {
  setActivePinia(createPinia())
  const store = useSystemStore()
  store.system = sampleSystem()
  store.setShowExpressionNodes(true)
  const nodes: GraphNode[] = store.currentNodes
  const edges: GraphEdge[] = store.currentEdges

  const expression = nodes.find((node) => node.id === 'Root._expr_sum')

  assert.isOk(expression)
  assert.deepEqual(expression.type, 'block')
  assert.deepEqual(edges.length, 3)
  assert.isOk(edges.some((edge) => edge.source === '__in_u' && edge.target === 'Root._expr_sum'))
})

test('systemStore derives sidebar connection entries aligned with canvas edges', () => {
  setActivePinia(createPinia())
  const store = useSystemStore()
  store.system = sampleSystem()

  const entries: ConnectionEntry[] = store.connectionEntries
  const edges: GraphEdge[] = store.currentEdges
  assert.deepEqual(
    entries.map((entry) => entry.edgeId),
    ['e_0', 'e_1', 'e_2'],
  )
  // 侧栏条目与画布边的 id 必须一一对应，否则点选无法联动。
  assert.deepEqual(
    edges.map((edge) => edge.id),
    entries.map((entry) => entry.edgeId),
  )

  const [first, second, third] = entries
  assert.deepEqual(first.src, 'Root::u')
  assert.deepEqual(first.dst, 'Root._expr_sum::a')
  assert.deepEqual(first.srcLabel, 'system::u')
  assert.deepEqual(first.dstLabel, '_expr_sum::a')
  assert.deepEqual(first.source, '__in_u')
  assert.deepEqual(first.target, 'Root._expr_sum')
  assert.deepEqual(first.srcExposed, true)
  assert.deepEqual(first.dstExposed, false)

  assert.deepEqual(second.source, 'Root._expr_sum')
  assert.deepEqual(second.target, 'Root.plant')
  assert.deepEqual(second.sourcePort, 'y')
  assert.deepEqual(second.targetPort, 'u')
  assert.deepEqual(second.srcExposed, false)
  assert.deepEqual(second.dstExposed, false)

  assert.deepEqual(third.target, '__out_y')
  assert.deepEqual(third.dstLabel, 'system::y')
  assert.deepEqual(third.dstExposed, true)
  assert.deepEqual(third.srcExposed, false)
})

test('systemStore derives Jacobian dependency entries and inspector metadata', () => {
  setActivePinia(createPinia())
  const store = useSystemStore()
  const system = sampleSystem()
  const jacobian = block('Root.effectiveness', [], ['value'])
  jacobian.type_id = 'Jacobian'
  jacobian.jacobian = {
    name: 'effectiveness',
    scope_path: 'Root',
    block_path: 'Root.effectiveness',
    result_path: 'Root.effectiveness::value',
    output_path: 'Root.plant::y',
    wrt_path: 'Root.plant::u',
    output_dim: [1],
    wrt_dim: [1],
    output_manifold: 'Euclidean',
    wrt_manifold: 'Euclidean',
  }
  system.blocks['Root.effectiveness'] = jacobian
  store.system = system

  const entries: JacobianEntry[] = store.jacobianEntries
  assert.deepEqual(
    entries.map((entry) => entry.edgeId),
    ['jac_0', 'jac_1'],
  )
  assert.deepEqual(
    entries.map((entry) => entry.role),
    ['output', 'wrt'],
  )
  // 虚拟边的 id 同样要和画布对得上。
  const edges: GraphEdge[] = store.currentEdges
  assert.deepEqual(
    edges.filter((edge) => edge.id.startsWith('jac_')).map((edge) => edge.id),
    entries.map((entry) => entry.edgeId),
  )

  assert.deepEqual(entries[0].src, 'Root.plant::y')
  assert.deepEqual(entries[0].srcLabel, 'plant::y')
  assert.deepEqual(entries[0].dstLabel, 'effectiveness::output')
  assert.deepEqual(entries[0].target, 'Root.effectiveness')
  assert.deepEqual(entries[0].name, 'effectiveness')
  assert.deepEqual(entries[0].request.output_path, 'Root.plant::y')
  // `Root.plant::u` 是连接的目标，因此求导变量要沿连接回溯到它真正的来源。
  assert.deepEqual(entries[1].src, 'Root._expr_sum::y')
  assert.deepEqual(entries[1].srcLabel, '_expr_sum::y')
  assert.deepEqual(entries[1].dstLabel, 'effectiveness::wrt')
  assert.deepEqual(entries[1].request.wrt_path, 'Root.plant::u')

  store.selectEdge('jac_0')
  assert.deepEqual(store.selectedKind, 'jacobianEdge')
  assert.deepEqual(store.selectedJacobian?.edgeId, 'jac_0')
  assert.deepEqual(store.selectedConnection, null)
  assert.deepEqual(store.selectedJacobianRequest?.name, 'effectiveness')
  assert.deepEqual(store.selectedNodeId, null)

  // 选中 Jacobian 块本身时，右栏仍要能补出求导元数据。
  store.selectNode('Root.effectiveness')
  assert.deepEqual(store.selectedKind, 'block')
  assert.deepEqual(store.selectedEdgeId, null)
  assert.deepEqual(store.selectedJacobianRequest?.output_path, 'Root.plant::y')
})

test('systemStore shares one highlight set between sidebar and canvas', () => {
  setActivePinia(createPinia())
  const store = useSystemStore()
  store.system = sampleSystem()

  store.selectEdge('e_1')
  assert.deepEqual(store.selectedKind, 'connection')
  assert.deepEqual(store.selectedConnection?.edgeId, 'e_1')
  assert.deepEqual(store.highlight.primaryEdge, 'e_1')
  assert.deepEqual(store.highlight.primaryNode, null)
  assert.deepEqual([...store.highlight.edges], ['e_1'])
  assert.deepEqual([...store.highlight.nodes].sort(), ['Root._expr_sum', 'Root.plant'])

  // 悬停优先于选中：划过侧栏时画布临时跟随，主高亮换成悬停节点。
  store.hoverNode('Root.plant')
  assert.deepEqual(store.activeNodeId, 'Root.plant')
  assert.deepEqual(store.highlight.primaryNode, 'Root.plant')
  assert.deepEqual([...store.highlight.edges].sort(), ['e_1', 'e_2'])
  assert.deepEqual([...store.highlight.nodes].sort(), ['Root._expr_sum', 'Root.plant', '__out_y'])

  store.clearHover()
  assert.deepEqual(store.activeNodeId, null)
  assert.deepEqual(store.activeEdgeId, 'e_1')
  assert.deepEqual(store.highlight.primaryNode, null)
  assert.deepEqual(store.highlight.primaryEdge, 'e_1')

  // 未选中节点时，悬停一条边会把它的两端一起纳入高亮。
  store.selectEdge(null)
  store.hoverEdge('e_2')
  assert.deepEqual(store.activeEdgeId, 'e_2')
  assert.deepEqual(store.highlight.primaryEdge, 'e_2')
  assert.deepEqual([...store.highlight.nodes].sort(), ['Root.plant', '__out_y'])

  store.clearHover()
  assert.deepEqual(store.activeEdgeId, null)
  assert.deepEqual(store.highlight.primaryEdge, null)
  assert.deepEqual(store.highlight.nodes.size, 0)
  assert.deepEqual(store.highlight.edges.size, 0)
})

/** 根 → `Root.inner_loop` → `Root.inner_loop.inner_loop` 的嵌套夹具。 */
function nestedSystem(): SystemData {
  const inner = sampleSystem()
  inner.name = 'inner_loop'
  inner.system_inputs = [portIr('Root.inner_loop::u', 'u')]
  inner.system_outputs = [portIr('Root.inner_loop::y', 'y')]

  const deepest = sampleSystem()
  deepest.name = 'inner_loop'
  deepest.system_inputs = [portIr('Root.inner_loop.inner_loop::u', 'u')]
  deepest.system_outputs = [portIr('Root.inner_loop.inner_loop::y', 'y')]
  inner.subsystems = [deepest]

  const root = sampleSystem()
  root.subsystems = [inner]
  return root
}

test('systemStore ranks breadcrumb candidates by prefix, leaf name and initials', () => {
  setActivePinia(createPinia())
  const store = useSystemStore()
  store.system = nestedSystem()

  const options: PathOption[] = store.pathOptions
  assert.deepEqual(
    options.map((option) => option.path),
    ['Root.inner_loop', 'Root.inner_loop.inner_loop'],
  )
  assert.deepEqual(
    options.map((option) => option.label),
    ['Root/inner_loop', 'Root/inner_loop/inner_loop'],
  )
  assert.deepEqual(
    options.map((option) => option.depth),
    [1, 2],
  )

  // 空查询优先列出当前层（根）下的子系统。
  assert.deepEqual(store.suggestPaths('')[0].path, 'Root.inner_loop')
  // 路径前缀匹配整棵树的候选。
  assert.deepEqual(store.suggestPaths('root.')[0].path, 'Root.inner_loop')
  // 首字母缩写 `il` 命中 `inner_loop`（`inner` + `loop`）。
  const initials: PathOption[] = store.suggestPaths('il')
  assert.deepEqual(
    initials.map((option) => option.path),
    ['Root.inner_loop', 'Root.inner_loop.inner_loop'],
  )
  // 子串也能命中，但没有前缀匹配时排在后面。
  assert.deepEqual(store.suggestPaths('loop').length, 2)
  assert.deepEqual(store.suggestPaths('nothing'), [])
})

test('systemStore jumps to a path and reports the navigation level', () => {
  setActivePinia(createPinia())
  const store = useSystemStore()
  store.system = nestedSystem()

  assert.isOk(store.jumpToPath('Root.inner_loop.inner_loop'))
  // 下钻到目标的父层，并选中目标子系统，由画布负责居中。
  assert.deepEqual(store.pathStack, ['Root.inner_loop'])
  assert.deepEqual(store.selectedNodeId, 'Root.inner_loop.inner_loop')
  const nested: BreadcrumbEntry[] = store.breadcrumbEntries
  // 面包屑走的是已下钻的父层，目标子系统本身处于选中态而不是已展开态。
  assert.deepEqual(
    nested.map((entry) => entry.name),
    ['Root', 'inner_loop'],
  )
  assert.deepEqual(
    nested.map((entry) => entry.level),
    [0, 1],
  )
  assert.deepEqual(
    nested.map((entry) => entry.isLast),
    [false, true],
  )
  // 当前层只剩一个子系统，它必须排在空查询候选的首位。
  assert.deepEqual(store.suggestPaths('')[0].path, 'Root.inner_loop.inner_loop')

  // 也可以直接用叶子名跳转（取先序遇到的第一个同名项）。
  assert.isOk(store.jumpToPath('inner_loop'))
  assert.deepEqual(store.pathStack, [])
  assert.deepEqual(store.selectedNodeId, 'Root.inner_loop')
  assert.deepEqual(store.suggestPaths('')[0].path, 'Root.inner_loop')

  // 跳回根系统会清空下钻路径与选中项。
  assert.isOk(store.jumpToPath('Root'))
  assert.deepEqual(store.pathStack, [])
  assert.deepEqual(store.selectedNodeId, null)
  const rootOnly: BreadcrumbEntry[] = store.breadcrumbEntries
  assert.deepEqual(
    rootOnly.map((entry) => entry.isLast),
    [true],
  )

  assert.deepEqual(store.jumpToPath(''), false)
  assert.deepEqual(store.jumpToPath('no_such_path'), false)
  assert.deepEqual(store.pathStack, [])
})

test('systemStore keeps descriptions when selecting and entering subsystems', () => {
  setActivePinia(createPinia())
  const store = useSystemStore()
  const root = sampleSystem()
  root.description = 'Root description\n\nSecond paragraph'
  root.blocks['Root.plant'].description = 'Plant description'
  const child = sampleSystem()
  child.name = 'child'
  child.description = 'Child description\nSecond line'
  child.system_inputs = [portIr('Root.child::u', 'u')]
  child.system_outputs = [portIr('Root.child::y', 'y')]
  child.blocks = {
    'Root.child.plant': block('Root.child.plant', ['u'], ['y']),
  }
  child.blocks['Root.child.plant'].description = 'Nested plant description'
  child.connections = []
  root.subsystems = [child]
  store.system = root

  assert.deepEqual(store.currentSystem?.description, root.description)
  store.selectNode('Root.plant')
  assert.deepEqual(store.selectedBlock?.description, 'Plant description')
  store.selectNode('Root.child')
  assert.deepEqual(store.selectedSubsystem?.description, child.description)
  store.enterSubsystem('Root.child')
  assert.deepEqual(store.currentSystem?.description, child.description)
  store.selectNode('Root.child.plant')
  assert.deepEqual(store.selectedBlock?.description, 'Nested plant description')
})
