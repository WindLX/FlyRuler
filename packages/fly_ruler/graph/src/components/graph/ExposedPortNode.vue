<script setup lang="ts">
import { computed } from 'vue'
import { Handle, Position } from '@vue-flow/core'
import type { GraphNode } from '@/types'

const props = defineProps<{
  data: GraphNode['data']
  type: 'exposedInput' | 'exposedOutput'
  selected?: boolean
}>()

const port = computed(() => props.data.ports?.[0])
</script>

<template>
  <div
    class="relative flex cursor-pointer items-center gap-2 rounded-full border bg-(--card-bg) px-3 py-1.5 shadow-(--shadow-soft) transition-all hover:shadow-(--shadow-elevated)"
    :class="[
      type === 'exposedInput'
        ? 'border-(--success)/30 text-(--success)'
        : 'border-(--accent)/30 text-(--accent)',
      selected ? 'border-(--accent) ring-2 ring-(--accent-soft)' : 'border-(--border-color)',
    ]"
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
