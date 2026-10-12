<script setup lang="ts">
// 本文件职责：系统级输入/输出端口的胶囊节点。
import { computed } from 'vue'
import { Handle, Position } from '@vue-flow/core'
import type { GraphNode } from '@/modelgraph/types'
import { nodeHighlightClass } from '@/modelgraph/utils/nodeHighlight'

/**
 * 组件对外属性。
 *
 * @property data 节点视图数据，`ports[0]` 即该暴露端口。
 * @property type 暴露方向，`exposedInput` 在右侧出线、`exposedOutput` 在左侧入线。
 * @property selected 是否为当前选中节点，缺省 `false`。
 * @property related 是否为与当前选中项关联的节点（弱高亮），缺省 `false`。
 */
const props = defineProps<{
  data: GraphNode['data']
  type: 'exposedInput' | 'exposedOutput'
  selected?: boolean
  related?: boolean
}>()

const port = computed(() => props.data.ports?.[0])

/**
 * 胶囊的边框类。默认态按方向用输入/输出自有配色，高亮态统一改用强调色层级；两者
 * 互斥，避免方向配色与高亮配色同时出现而让高亮被稀释。
 */
const stateClass = computed(
  () =>
    nodeHighlightClass(props.selected, props.related) ||
    (props.type === 'exposedInput' ? 'border-(--success)/30' : 'border-(--accent)/30'),
)
</script>

<template>
  <div
    class="relative flex cursor-pointer items-center gap-2 rounded-full border bg-(--card-bg) px-3 py-1.5 shadow-(--shadow-soft) transition-all hover:shadow-(--shadow-elevated)"
    :class="[type === 'exposedInput' ? 'text-(--success)' : 'text-(--accent)', stateClass]"
  >
    <Handle
      v-if="type === 'exposedInput'"
      :id="data.name"
      type="source"
      :position="Position.Right"
      class="h-2! w-2! rounded-full! bg-(--success)! shadow-(--shadow-elevated)!"
    />
    <span
      class="rounded px-1 py-px text-[10px] font-semibold tracking-wide uppercase"
      :class="
        type === 'exposedInput'
          ? 'bg-(--success)/10 text-(--success)'
          : 'bg-(--accent)/10 text-(--accent)'
      "
      >{{ type === 'exposedInput' ? 'IN' : 'OUT' }}</span
    >
    <span
      class="max-w-50 min-w-0 truncate text-xs font-medium text-(--text-primary)"
      :title="data.name"
      >{{ data.name }}</span
    >
    <span v-if="port" class="font-mono text-[10px] text-(--text-disabled)"
      >[{{ port.dim?.join(',') || '-' }}]</span
    >
    <span v-if="port?.unit" class="text-[10px] text-(--text-muted)">{{ port.unit }}</span>
    <Handle
      v-if="type === 'exposedOutput'"
      :id="data.name"
      type="target"
      :position="Position.Left"
      class="h-2! w-2! rounded-full! bg-(--accent)! shadow-(--shadow-elevated)!"
    />
  </div>
</template>
