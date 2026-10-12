<script setup lang="ts">
// 本文件职责：表达式/Effect/Jacobian 的紧凑节点，省略端口明细。
import { computed } from 'vue'
import { Handle, Position } from '@vue-flow/core'
import type { GraphNode } from '@/modelgraph/types'
import { nodeHighlightClass } from '@/modelgraph/utils/nodeHighlight'

/**
 * 组件对外属性。
 *
 * @property data 节点视图数据，据此决定显示 `EXPR`/`EFFECT`/`JAC` 标签。
 * @property selected 是否为当前选中节点，缺省 `false`。
 * @property related 是否为与当前选中项关联的节点（弱高亮），缺省 `false`。
 */
const props = defineProps<{
  data: GraphNode['data']
  selected?: boolean
  related?: boolean
}>()

const inputs = computed(() => props.data.ports?.filter((port) => port.kind === 'input') ?? [])
const outputs = computed(() => props.data.ports?.filter((port) => port.kind === 'output') ?? [])
const compactLabel = computed(() => {
  if (props.data.semanticKind === 'effect') return 'EFFECT'
  if (props.data.semanticKind === 'jacobian') return 'JAC'
  return 'EXPR'
})

function handleTop(index: number, total: number) {
  if (total <= 1) return '50%'
  return `${((index + 1) / (total + 1)) * 100}%`
}

/** 紧凑节点的高亮态文字比默认态更亮，便于在缩小视图里认出关联表达式。 */
const stateClass = computed(() => {
  const highlight = nodeHighlightClass(props.selected, props.related)
  return highlight
    ? `${highlight} text-(--text-secondary)`
    : 'border-(--border-color) text-(--text-muted)'
})
</script>

<template>
  <div
    class="relative flex min-h-7 w-22 cursor-pointer items-center justify-center rounded-full border bg-(--panel-muted) px-2 py-1 text-[10px] shadow-(--shadow-soft) transition-all hover:shadow-(--shadow-elevated)"
    :class="stateClass"
  >
    <Handle
      v-for="(port, index) in inputs"
      :id="port.name"
      :key="`in:${port.name}`"
      type="target"
      :position="Position.Left"
      class="-left-1.5! h-1.5! w-1.5! rounded-full! bg-(--success)! opacity-80!"
      :style="{ top: handleTop(index, inputs.length) }"
    />

    <div class="flex min-w-0 items-center gap-1">
      <span
        class="shrink-0 rounded px-1 py-px font-semibold tracking-wide"
        :class="`node-kind-${data.semanticKind}`"
      >
        {{ compactLabel }}
      </span>
      <span class="max-w-10 min-w-0 truncate font-medium" :title="data.name">{{ data.name }}</span>
    </div>

    <Handle
      v-for="(port, index) in outputs"
      :id="port.name"
      :key="`out:${port.name}`"
      type="source"
      :position="Position.Right"
      class="-right-1.5! h-1.5! w-1.5! rounded-full! bg-(--accent)! opacity-80!"
      :style="{ top: handleTop(index, outputs.length) }"
    />
  </div>
</template>

<style scoped>
.node-kind-expr {
  color: var(--node-expression);
  background: color-mix(in srgb, var(--node-expression) 12%, transparent);
}

.node-kind-effect {
  color: var(--node-effect);
  background: color-mix(in srgb, var(--node-effect) 12%, transparent);
}

.node-kind-jacobian {
  color: var(--node-jacobian);
  background: color-mix(in srgb, var(--node-jacobian) 12%, transparent);
}
</style>
