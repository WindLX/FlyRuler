<script setup lang="ts">
// 本文件职责：Vue Flow 画布，注入节点/边并处理自动布局与选中。
import { computed, nextTick, watch } from 'vue'
import { VueFlow, useNodesInitialized, useVueFlow, type NodeMouseEvent } from '@vue-flow/core'
import { Background } from '@vue-flow/background'
import { Controls } from '@vue-flow/controls'
import { MiniMap } from '@vue-flow/minimap'
import { useSystemStore } from '@/stores/systemStore'
import { autoLayout } from '@/composables/useAutoLayout'
import BlockNode from './BlockNode.vue'
import ExpressionNode from './ExpressionNode.vue'
import SubsystemNode from './SubsystemNode.vue'
import ExposedPortNode from './ExposedPortNode.vue'
import { useI18n } from 'vue-i18n'

const systemStore = useSystemStore()
const { t } = useI18n()

const rawNodes = computed(() => systemStore.currentNodes)
const rawEdges = computed(() => systemStore.currentEdges)

const nodes = computed(() => autoLayout(rawNodes.value, rawEdges.value))
const edges = computed(() => rawEdges.value)
const expandExpressionNodes = computed({
  get: () => systemStore.showExpressionNodes,
  set: (value: boolean) => systemStore.setShowExpressionNodes(value),
})
const layoutKey = computed(() =>
  [
    systemStore.pathStack.join('/'),
    nodes.value.map((node) => node.id).join('|'),
    edges.value
      .map(
        (edge) =>
          `${edge.id}:${edge.source}:${edge.sourceHandle ?? ''}->${edge.target}:${edge.targetHandle ?? ''}`,
      )
      .join('|'),
  ].join('::'),
)

const nodesInitialized = useNodesInitialized()
const { fitView, setViewport } = useVueFlow()
let fitRequestId = 0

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

watch(
  [layoutKey, nodesInitialized],
  async ([, initialized], [, oldInitialized]) => {
    if (!initialized) return
    const requestId = ++fitRequestId
    await settleLayout()
    if (requestId !== fitRequestId || nodes.value.length === 0) return

    if (!oldInitialized) {
      await setViewport({ x: 0, y: 0, zoom: 1 }, { duration: 0 })
    }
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

function onNodeClick({ node }: NodeMouseEvent) {
  systemStore.selectNode(node.id)
}

function onNodeDoubleClick({ node }: NodeMouseEvent) {
  if (node.type === 'subsystem') {
    systemStore.enterSubsystem(node.id)
  }
}

function onPaneClick() {
  systemStore.selectNode(null)
}
</script>

<template>
  <div class="relative h-full w-full overflow-hidden rounded-md border border-(--border-color)">
    <VueFlow
      :nodes="nodes"
      :edges="edges"
      :fit-view-on-init="false"
      :nodes-connectable="false"
      :snap-to-grid="true"
      :snap-grid="[10, 10]"
      @node-click="onNodeClick"
      @node-double-click="onNodeDoubleClick"
      @pane-click="onPaneClick"
    >
      <Background pattern-color="var(--border-color)" :gap="20" />
      <Controls />
      <MiniMap
        mask-color="rgba(15, 23, 42, 0.1)"
        node-color="var(--accent)"
        :node-border-radius="4"
      />

      <div
        class="absolute top-3 right-3 z-10 flex items-center gap-2 rounded-md border border-(--border-color) bg-(--card-bg)/90 px-2.5 py-1.5 text-xs text-(--text-secondary) shadow-(--shadow-soft) backdrop-blur"
      >
        <input
          id="expand-expression-nodes"
          v-model="expandExpressionNodes"
          type="checkbox"
          class="h-3.5 w-3.5 accent-(--accent)"
        />
        <label for="expand-expression-nodes" class="cursor-pointer select-none">
          {{ t('graph.expandExpressionNodes') }}
        </label>
      </div>

      <template #node-block="nodeProps">
        <BlockNode :data="nodeProps.data" :selected="nodeProps.selected" />
      </template>
      <template #node-expression="nodeProps">
        <ExpressionNode :data="nodeProps.data" :selected="nodeProps.selected" />
      </template>
      <template #node-subsystem="nodeProps">
        <SubsystemNode
          :data="nodeProps.data"
          :selected="nodeProps.selected"
          @enter="systemStore.enterSubsystem(nodeProps.id)"
        />
      </template>
      <template #node-exposedInput="nodeProps">
        <ExposedPortNode
          :data="nodeProps.data"
          :selected="nodeProps.selected"
          type="exposedInput"
        />
      </template>
      <template #node-exposedOutput="nodeProps">
        <ExposedPortNode
          :data="nodeProps.data"
          :selected="nodeProps.selected"
          type="exposedOutput"
        />
      </template>
    </VueFlow>

    <!-- Loading overlay -->
    <div
      v-if="systemStore.loading"
      class="absolute inset-0 z-10 flex items-center justify-center bg-(--shell-bg)/80"
    >
      <div class="text-sm text-(--text-muted)">{{ t('graph.loading') }}</div>
    </div>

    <!-- Error overlay -->
    <div
      v-else-if="systemStore.error"
      class="absolute inset-0 flex items-center justify-center bg-(--shell-bg)/80"
    >
      <div class="text-sm text-(--danger)">{{ systemStore.error }}</div>
    </div>

    <!-- Empty state -->
    <div
      v-else-if="!systemStore.system"
      class="absolute inset-0 z-10 flex flex-col items-center justify-center gap-2"
    >
      <div class="text-sm font-medium text-(--text-muted)">{{ t('graph.emptyTitle') }}</div>
      <div class="text-xs text-(--text-disabled)">
        {{ t('graph.emptyDescription') }}
      </div>
    </div>
  </div>
</template>
