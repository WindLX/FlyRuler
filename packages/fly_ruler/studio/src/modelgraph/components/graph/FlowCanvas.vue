<script setup lang="ts">
// 本文件职责：Vue Flow 画布，注入节点/边、执行自动布局与测量校正，并把选中与
// 悬停状态在画布与左右侧栏之间双向同步。
import { computed, nextTick, ref, watch } from 'vue'
import { VueFlow, useVueFlow, type EdgeMouseEvent, type NodeMouseEvent } from '@vue-flow/core'
import { Background } from '@vue-flow/background'
import { MiniMap } from '@vue-flow/minimap'
import { Lock, Maximize, Unlock, ZoomIn, ZoomOut } from 'lucide-vue-next'
import { useSystemStore } from '@/modelgraph/stores/systemStore'
import { autoLayout, type NodeSizeOverrides } from '@/modelgraph/composables/useAutoLayout'
import type { GraphEdge, GraphNode } from '@/modelgraph/types'
import BlockNode from './BlockNode.vue'
import ExpressionNode from './ExpressionNode.vue'
import SubsystemNode from './SubsystemNode.vue'
import ExposedPortNode from './ExposedPortNode.vue'
import { useModelGraphI18n } from '@/modelgraph/i18n/useModelGraphI18n'
import { currentDocumentStoreId } from '@/composables/documentContext'
import NodesInitializedObserver from './NodesInitializedObserver.vue'

const systemStore = useSystemStore()
const { t } = useModelGraphI18n()
const props = defineProps<{ initialViewport?: { x: number; y: number; zoom: number } }>()
const emit = defineEmits<{ viewportChange: [viewport: { x: number; y: number; zoom: number }] }>()
const savedViewport = props.initialViewport ? { ...props.initialViewport } : undefined
const flowId = `studio-model-flow:${currentDocumentStoreId()}`

const rawNodes = computed<GraphNode[]>(() => systemStore.currentNodes)
const rawEdges = computed<GraphEdge[]>(() => systemStore.currentEdges)

/** 由真实 DOM 测量得到的节点尺寸；首轮按估算布局，随后用它做一次校正重排。 */
const measuredSizes = ref<NodeSizeOverrides>({})

const nodes = computed(() => autoLayout(rawNodes.value, rawEdges.value, measuredSizes.value))
const expandExpressionNodes = computed({
  get: () => systemStore.showExpressionNodes,
  set: (value: boolean) => systemStore.setShowExpressionNodes(value),
})

const highlight = computed(() => systemStore.highlight)

/**
 * 判断一个节点是否是当前主高亮项。
 *
 * @param id 节点 id。
 * @returns 是主高亮时为 `true`。
 */
function isPrimaryNode(id: string): boolean {
  return highlight.value.primaryNode === id
}

/**
 * 判断一个节点是否是与当前选中/悬停项关联的弱高亮项。
 *
 * @param id 节点 id。
 * @returns 是关联项且不是主高亮时为 `true`。
 */
function isRelatedNode(id: string): boolean {
  return highlight.value.nodes.has(id) && highlight.value.primaryNode !== id
}

/**
 * 计算一条边的描边风格：主高亮用强调色加粗，关联边用柔强调色，Jacobian 虚拟边
 * 用 Jacobian 配色并保持虚线动画。
 *
 * @param edge 画布边。
 * @returns Vue Flow 边可用的内联样式。
 */
function edgeStyle(edge: GraphEdge): Record<string, string> {
  const isJacobian = edge.id.startsWith('jac_')
  const isPrimary = highlight.value.primaryEdge === edge.id
  const isRelated = !isPrimary && highlight.value.edges.has(edge.id)
  const base = isJacobian ? 'var(--node-jacobian)' : 'var(--border-color)'

  return {
    stroke: isPrimary ? 'var(--accent)' : isRelated ? 'var(--accent-muted)' : base,
    strokeWidth: isPrimary ? '2.5' : isRelated ? '2' : '1.25',
  }
}

const edges = computed(() =>
  rawEdges.value.map((edge) => ({
    ...edge,
    animated: edge.id.startsWith('jac_'),
    style: edgeStyle(edge),
    zIndex: highlight.value.primaryEdge === edge.id ? 10 : 0,
  })),
)

const layoutKey = computed(() =>
  [
    systemStore.pathStack.join('/'),
    nodes.value.map((node) => `${node.id}:${node.type}:${node.data.ports?.length ?? 0}`).join('|'),
    edges.value
      .map(
        (edge) =>
          `${edge.id}:${edge.source}:${edge.sourceHandle ?? ''}->${edge.target}:${edge.targetHandle ?? ''}`,
      )
      .join('|'),
  ].join('::'),
)

const nodesInitialized = ref(false)
const { dimensions, fitView, getNodes, nodesDraggable, setViewport, viewport, zoomIn, zoomOut } =
  useVueFlow(flowId)

watch(viewport, (value) => emit('viewportChange', { x: value.x, y: value.y, zoom: value.zoom }), {
  deep: true,
})

/** 是否锁定节点位置（锁定后仍可选中、缩放与平移）。 */
const draggingLocked = ref(false)

watch(draggingLocked, (locked) => {
  nodesDraggable.value = !locked
})

/**
 * 让全部节点重新适配到视口，供左下角工具条的"适配画布"按钮调用。
 *
 * @returns 适配完成后的 promise。
 */
function fitAllNodes() {
  return fitView({
    nodes: nodes.value.map((node) => node.id),
    padding: 0.16,
    maxZoom: 1.1,
    minZoom: 0.03,
    duration: 200,
  })
}
let fitRequestId = 0
let initialViewportApplied = false
let laidOutKey = ''
/** 已经做过测量校正的布局签名，保证每个签名最多校正一次。 */
let correctedForKey = ''

function nextAnimationFrame() {
  return new Promise<void>((resolve) => {
    requestAnimationFrame(() => resolve())
  })
}

async function settleLayout() {
  await nextTick()
  await nextAnimationFrame()
  await nextAnimationFrame()
}

/**
 * 读取 Vue Flow 测量到的真实节点尺寸。
 *
 * @returns 以节点 id 为键的尺寸表；一个都没测到时为 `null`。
 */
function measureNodes(): NodeSizeOverrides | null {
  const current = getNodes.value
  if (current.length === 0) return null
  const measured: NodeSizeOverrides = {}
  for (const node of current) {
    const width = node.dimensions?.width
    const height = node.dimensions?.height
    if (!width || !height) continue
    measured[node.id] = { width, height }
  }
  return Object.keys(measured).length > 0 ? measured : null
}

/**
 * 比较两份尺寸表是否有超过 1px 的变化，避免亚像素抖动触发重排。
 *
 * @param left 新测量结果。
 * @param right 上次用于布局的尺寸。
 * @returns 有明显差异时为 `true`。
 */
function sizesDiffer(left: NodeSizeOverrides, right: NodeSizeOverrides): boolean {
  const ids = new Set([...Object.keys(left), ...Object.keys(right)])
  for (const id of ids) {
    const a = left[id]
    const b = right[id]
    if (!a || !b) return true
    if (Math.abs((a.width ?? 0) - (b.width ?? 0)) > 1) return true
    if (Math.abs((a.height ?? 0) - (b.height ?? 0)) > 1) return true
  }
  return false
}

/**
 * 用真实测量尺寸做一次校正重排。每个布局签名只校正一次，防止"测量 → 重排 →
 * 再测量"形成循环。
 *
 * @param key 当前布局签名。
 * @returns 真的触发了一次重排时为 `true`。
 */
async function correctLayout(key: string): Promise<boolean> {
  if (correctedForKey === key) return false
  const measured = measureNodes()
  correctedForKey = key
  if (!measured || !sizesDiffer(measured, measuredSizes.value)) return false
  measuredSizes.value = measured
  await settleLayout()
  return true
}

watch(
  [layoutKey, nodesInitialized, () => dimensions.value.width, () => dimensions.value.height],
  async ([key, initialized, width, height]) => {
    if (!initialized || width <= 0 || height <= 0) return
    const requestId = ++fitRequestId
    await settleLayout()
    if (requestId !== fitRequestId) return

    await correctLayout(key)
    if (requestId !== fitRequestId || nodes.value.length === 0) return

    if (!initialViewportApplied) {
      if (savedViewport) {
        await setViewport(savedViewport, { duration: 0 })
      } else if (systemStore.selectedNodeId) {
        await ensureVisible([systemStore.selectedNodeId])
      } else {
        await fitView({
          nodes: nodes.value.map((node) => node.id),
          padding: 0.16,
          maxZoom: 1.1,
          minZoom: 0.03,
          duration: 0,
        })
      }
      initialViewportApplied = true
      laidOutKey = key
      return
    }
    if (key === laidOutKey) return
    laidOutKey = key
    await fitView({
      nodes: nodes.value.map((node) => node.id),
      padding: 0.16,
      maxZoom: 1.1,
      minZoom: 0.03,
      duration: 0,
    })
  },
  { immediate: true, flush: 'post' },
)

/**
 * 计算一个节点在屏幕坐标系里的包围盒。
 *
 * @param id 节点 id。
 * @returns 屏幕坐标包围盒；节点尚未初始化时为 `null`。
 */
function nodeBox(id: string) {
  const internal = getNodes.value.find((node) => node.id === id)
  if (!internal) return null
  const { x, y, zoom } = viewport.value
  const width = internal.dimensions?.width ?? 0
  const height = internal.dimensions?.height ?? 0
  const left = internal.position.x * zoom + x
  const top = internal.position.y * zoom + y
  return { left, top, right: left + width * zoom, bottom: top + height * zoom }
}

/**
 * 只在目标节点不在视口内时才移动视口，避免侧栏点选导致画布频繁跳动。
 *
 * @param ids 需要可见的节点 id 列表。
 */
async function ensureVisible(ids: string[]) {
  const boxes = ids
    .map((id) => nodeBox(id))
    .filter((box): box is NonNullable<ReturnType<typeof nodeBox>> => box !== null)
  if (boxes.length === 0) return

  const padding = 24
  const { width, height } = dimensions.value
  const visible = boxes.every(
    (box) =>
      box.left >= padding &&
      box.top >= padding &&
      box.right <= width - padding &&
      box.bottom <= height - padding,
  )
  if (visible) return

  await fitView({ nodes: ids, padding: 0.35, maxZoom: 1.1, minZoom: 0.03, duration: 300 })
}

watch(
  () => [systemStore.selectedNodeId, systemStore.selectedEdgeId] as const,
  async ([nodeId, edgeId]) => {
    if (!nodesInitialized.value || !initialViewportApplied) return
    if (edgeId) {
      const edge = rawEdges.value.find((item) => item.id === edgeId)
      if (edge) await ensureVisible([edge.source, edge.target])
      return
    }
    if (nodeId) await ensureVisible([nodeId])
  },
)

function onNodeClick({ node }: NodeMouseEvent) {
  systemStore.selectNode(node.id)
}

function onNodeDoubleClick({ node }: NodeMouseEvent) {
  if (node.type === 'subsystem') {
    systemStore.enterSubsystem(node.id)
  }
}

function onNodeMouseEnter({ node }: NodeMouseEvent) {
  systemStore.hoverNode(node.id)
}

function onNodeMouseLeave() {
  systemStore.clearHover()
}

function onEdgeClick({ edge }: EdgeMouseEvent) {
  systemStore.selectEdge(edge.id)
}

function onEdgeMouseEnter({ edge }: EdgeMouseEvent) {
  systemStore.hoverEdge(edge.id)
}

function onEdgeMouseLeave() {
  systemStore.clearHover()
}

function onPaneClick() {
  systemStore.selectNode(null)
  systemStore.selectEdge(null)
}
</script>

<template>
  <div
    class="relative h-full w-full overflow-hidden rounded-md border border-(--border-color)"
    :data-flow-id="flowId"
  >
    <VueFlow
      :id="flowId"
      :nodes="nodes"
      :edges="edges"
      :fit-view-on-init="false"
      :nodes-connectable="false"
      :snap-to-grid="true"
      :snap-grid="[10, 10]"
      @node-click="onNodeClick"
      @node-double-click="onNodeDoubleClick"
      @node-mouse-enter="onNodeMouseEnter"
      @node-mouse-leave="onNodeMouseLeave"
      @edge-click="onEdgeClick"
      @edge-mouse-enter="onEdgeMouseEnter"
      @edge-mouse-leave="onEdgeMouseLeave"
      @pane-click="onPaneClick"
    >
      <NodesInitializedObserver @update="nodesInitialized = $event" />
      <Background pattern-color="var(--border-color)" :gap="20" />
      <MiniMap
        mask-color="rgba(15, 23, 42, 0.1)"
        node-color="var(--accent)"
        :node-border-radius="4"
      />

      <div
        class="pointer-events-auto absolute bottom-3 left-3 z-10 flex items-center gap-0.5 rounded-md border border-(--border-color) bg-(--card-bg) px-0.5 py-0.5 shadow-(--shadow-soft)"
      >
        <button
          type="button"
          class="canvas-control"
          :title="t('graph.zoomIn')"
          :aria-label="t('graph.zoomIn')"
          @click="zoomIn({ duration: 150 })"
        >
          <ZoomIn class="h-3.5 w-3.5" />
        </button>
        <button
          type="button"
          class="canvas-control"
          :title="t('graph.zoomOut')"
          :aria-label="t('graph.zoomOut')"
          @click="zoomOut({ duration: 150 })"
        >
          <ZoomOut class="h-3.5 w-3.5" />
        </button>
        <button
          type="button"
          class="canvas-control"
          :title="t('graph.fitView')"
          :aria-label="t('graph.fitView')"
          @click="fitAllNodes()"
        >
          <Maximize class="h-3.5 w-3.5" />
        </button>
        <span class="canvas-control-divider" aria-hidden="true" />
        <button
          type="button"
          class="canvas-control"
          :aria-pressed="draggingLocked"
          :title="draggingLocked ? t('graph.unlockNodes') : t('graph.lockNodes')"
          :aria-label="draggingLocked ? t('graph.unlockNodes') : t('graph.lockNodes')"
          @click="draggingLocked = !draggingLocked"
        >
          <Lock v-if="draggingLocked" class="h-3.5 w-3.5" />
          <Unlock v-else class="h-3.5 w-3.5" />
        </button>
      </div>

      <div
        class="absolute top-2 right-2 z-10 flex items-center gap-1.5 rounded-md border border-(--border-color) bg-(--card-bg)/90 px-2 py-1 text-[11px] text-(--text-secondary) shadow-(--shadow-soft) backdrop-blur"
      >
        <input
          id="expand-expression-nodes"
          v-model="expandExpressionNodes"
          type="checkbox"
          class="h-3 w-3 accent-(--accent)"
        />
        <label for="expand-expression-nodes" class="cursor-pointer select-none">
          {{ t('graph.expandExpressionNodes') }}
        </label>
      </div>

      <template #node-block="nodeProps">
        <BlockNode
          :data="nodeProps.data"
          :selected="isPrimaryNode(nodeProps.id)"
          :related="isRelatedNode(nodeProps.id)"
        />
      </template>
      <template #node-expression="nodeProps">
        <ExpressionNode
          :data="nodeProps.data"
          :selected="isPrimaryNode(nodeProps.id)"
          :related="isRelatedNode(nodeProps.id)"
        />
      </template>
      <template #node-subsystem="nodeProps">
        <SubsystemNode
          :data="nodeProps.data"
          :selected="isPrimaryNode(nodeProps.id)"
          :related="isRelatedNode(nodeProps.id)"
          @enter="systemStore.enterSubsystem(nodeProps.id)"
        />
      </template>
      <template #node-exposedInput="nodeProps">
        <ExposedPortNode
          :data="nodeProps.data"
          :selected="isPrimaryNode(nodeProps.id)"
          :related="isRelatedNode(nodeProps.id)"
          type="exposedInput"
        />
      </template>
      <template #node-exposedOutput="nodeProps">
        <ExposedPortNode
          :data="nodeProps.data"
          :selected="isPrimaryNode(nodeProps.id)"
          :related="isRelatedNode(nodeProps.id)"
          type="exposedOutput"
        />
      </template>
    </VueFlow>

    <!-- Loading overlay -->
    <div
      v-if="systemStore.loading"
      class="absolute inset-0 z-10 flex items-center justify-center bg-(--shell-bg)/80"
    >
      <div class="text-[11px] text-(--text-muted)">{{ t('graph.loading') }}</div>
    </div>

    <!-- Error overlay -->
    <div
      v-else-if="systemStore.error"
      class="absolute inset-0 flex items-center justify-center bg-(--shell-bg)/80"
    >
      <div class="text-[11px] text-(--danger)">{{ systemStore.error }}</div>
    </div>

    <!-- Empty state -->
    <div
      v-else-if="!systemStore.system"
      class="absolute inset-0 z-10 flex flex-col items-center justify-center gap-1.5"
    >
      <div class="text-[11px] font-medium text-(--text-muted)">{{ t('graph.emptyTitle') }}</div>
      <div class="text-[11px] text-(--text-disabled)">
        {{ t('graph.emptyDescription') }}
      </div>
    </div>
  </div>
</template>
