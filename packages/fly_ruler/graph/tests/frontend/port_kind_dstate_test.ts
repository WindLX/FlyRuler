import { resolve } from 'node:path'
import { readFileSync } from 'node:fs'
// 本文件职责：锁定「core 输出的端口 kind 字面量是 dstate」这一约定——
// (1) store 会把 kind 为 dstate 的离散状态端口带进节点端口列表，Inspector 的
//     DSTATE 分组因此非空；
// (2) 视图层与 server schema 不再残留旧的 'discrete_state' kind 字面量，
//     同时 discrete_states 字段名与 XD 徽标保持不变。
import { assert, test } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'
import { useSystemStore } from '../../src/stores/systemStore.ts'
import type { BlockData, GraphNode, PortData, PortDecl, SystemData } from '../../src/types/index.ts'

const SOURCE_ROOT = resolve(process.cwd(), 'src')
/** server 源码根，用于断言 schema 的 kind 联合类型与前端同步。 */
const TYPE_ROOT = resolve(process.cwd(), 'src/types')

/** 读取 `src/` 下的源码文本，用于断言视图层的 kind 字面量。 */
function readSource(relative: string): string {
  return readFileSync(resolve(SOURCE_ROOT, relative), 'utf8')
}

/** 造一个端口声明；kind 受 `PortKind` 约束，回退旧字面量会直接编译失败。 */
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

/** 造一个只含一个离散状态端口的块。 */
function dstateBlock(path: string): BlockData {
  return {
    key: path,
    type_id: 'test',
    config: {},
    inputs: {},
    outputs: {},
    states: {},
    discrete_states: {
      mode: portDecl(`${path}::mode`, 'mode', 'dstate'),
    },
    params: {},
    output_exprs: {},
    dynamics: {},
    next_step: {},
    constraints: {},
    effects: {},
  }
}

/** 造一个只含离散状态块的系统。 */
function dstateSystem(): SystemData {
  const path = 'Root.plant'
  return {
    schema: 'fly-ruler.system-ir',
    name: 'Root',
    blocks: { [path]: dstateBlock(path) },
    connections: [],
    system_inputs: [],
    system_outputs: [],
    resources: {},
    subsystems: [],
  }
}

test('dstate ports reach node data and fill the Inspector DSTATE group', () => {
  setActivePinia(createPinia())
  const store = useSystemStore()
  store.system = dstateSystem()

  const nodes: GraphNode[] = store.currentNodes
  const node = nodes.find((entry) => entry.id === 'Root.plant')
  assert.isOk(node)
  const ports: PortData[] = node.data.ports ?? []
  // Inspector 的 DSTATE 分组就是这条过滤器的结果，必须非空。
  const dstatePorts = ports.filter((port) => port.kind === 'dstate')
  assert.deepEqual(dstatePorts.length, 1)
  assert.deepEqual(dstatePorts[0].name, 'mode')
})

test('view and server sources use the dstate kind literal', () => {
  const legacy = /['"]discrete_state['"]/
  const sources = [
    'components/panels/InspectorPanel.vue',
    'components/graph/BlockNode.vue',
    'components/panels/SystemOverviewPanel.vue',
    'types/index.ts',
  ] as const

  for (const relative of sources) {
    assert.isOk(
      !legacy.test(readSource(relative)),
      `${relative} 不应再出现离散状态的旧 kind 字面量`,
    )
  }

  const inspector = readSource('components/panels/InspectorPanel.vue')
  assert.isOk(inspector.includes("p.kind === 'dstate'"))

  const blockNode = readSource('components/graph/BlockNode.vue')
  assert.isOk(blockNode.includes("p.kind === 'dstate'"))
  // 显示不变：离散状态仍然是 XD 徽标。
  assert.isOk(blockNode.includes("port.kind === 'dstate' ? 'XD' : 'X'"))

  const overview = readSource('components/panels/SystemOverviewPanel.vue')
  assert.isOk(overview.includes("if (kind === 'dstate') return 'XD'"))

  const types = readSource('types/index.ts')
  assert.isOk(/PortKind = [^\n]*'dstate'/.test(types))

  // 字段名与 kind 字面量是两件事：离散状态字段必须保留原名。
  const systemStore = readSource('stores/systemStore.ts')
  assert.isOk(systemStore.includes('block.discrete_states'))

  // 系统 IR 类型与前端同步维护。
  const schema = readFileSync(resolve(TYPE_ROOT, 'system.ts'), 'utf8')
  assert.isOk(schema.includes("'dstate'"))
  assert.isOk(!legacy.test(schema))
})
