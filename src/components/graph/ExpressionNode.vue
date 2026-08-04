<script setup lang="ts">
import { computed } from 'vue'
import { Handle, Position } from '@vue-flow/core'
import type { GraphNode } from '@/types'

const props = defineProps<{
  data: GraphNode['data']
  selected?: boolean
}>()

const inputs = computed(() => props.data.ports?.filter((port) => port.kind === 'input') ?? [])
const outputs = computed(() => props.data.ports?.filter((port) => port.kind === 'output') ?? [])
const shortName = computed(() => {
  const name = props.data.name.split('.').at(-1) ?? props.data.name
  return name.replace(/^_expr_/, '')
})
const compactLabel = computed(() => props.data.compactLabel ?? 'expr')

function handleTop(index: number, total: number) {
  if (total <= 1) return '50%'
  return `${((index + 1) / (total + 1)) * 100}%`
}
</script>

<template>
  <div
    class="relative flex min-h-7 w-22 cursor-pointer items-center justify-center rounded-full border bg-(--panel-muted) px-2 py-1 text-[10px] shadow-(--shadow-soft) transition-all hover:shadow-(--shadow-elevated)"
    :class="
      selected
        ? 'border-(--accent) ring-2 ring-(--accent-soft)'
        : 'border-(--border-color) text-(--text-muted)'
    "
    :title="data.name"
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
        class="shrink-0 rounded bg-(--text-muted)/10 px-1 py-px font-semibold tracking-wide text-(--text-muted) uppercase"
      >
        {{ compactLabel }}
      </span>
      <span class="max-w-10 min-w-0 truncate font-medium">{{ shortName }}</span>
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
