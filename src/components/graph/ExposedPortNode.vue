<script setup lang="ts">
import { Handle, Position } from "@vue-flow/core";
import type { GraphNode } from "@/types";

const props = defineProps<{
  data: GraphNode["data"];
  type: "exposedInput" | "exposedOutput";
}>();
</script>

<template>
  <div
    class="relative flex items-center gap-2 rounded-full border px-3 py-1 text-xs font-medium shadow-sm"
    :class="[
      type === 'exposedInput'
        ? 'border-(--success) bg-(--card-bg) text-(--success)'
        : 'border-(--accent) bg-(--card-bg) text-(--accent)',
    ]"
  >
    <Handle
      v-if="type === 'exposedInput'"
      type="source"
      :position="Position.Right"
      :id="data.name"
      class="!-right-[5px] !h-2 !w-2 !border !border-[var(--card-bg)] !bg-[var(--success)]"
    />
    <Handle
      v-if="type === 'exposedOutput'"
      type="target"
      :position="Position.Left"
      :id="data.name"
      class="!-left-[5px] !h-2 !w-2 !border !border-[var(--card-bg)] !bg-[var(--accent)]"
    />
    {{ data.name }}
  </div>
</template>
