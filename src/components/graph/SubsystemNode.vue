<script setup lang="ts">
import { Handle, Position } from "@vue-flow/core";
import type { GraphNode } from "@/types";

const props = defineProps<{
  data: GraphNode["data"];
}>();

const emit = defineEmits<{
  (e: "enter"): void;
}>();

function onDoubleClick() {
  emit("enter");
}
</script>

<template>
  <div
    class="relative rounded-md border-2 border-dashed border-(--warning) bg-(--card-bg-soft) shadow-sm cursor-pointer hover:border-[var(--accent)] transition-colors"
    :style="{ minWidth: '140px', minHeight: '60px' }"
    @dblclick="onDoubleClick"
  >
    <!-- Header -->
    <div class="px-3 py-2">
      <div class="text-xs font-semibold text-(--text-primary) truncate">
        {{ data.name }}
      </div>
      <div class="text-[10px] text-[var(--text-muted)]">
        {{ data.blockCount }} blocks, {{ data.subsystemCount }} subsystems
      </div>
    </div>

    <!-- Exposed input handle on left -->
    <Handle
      type="target"
      :position="Position.Left"
      id="__subsystem_in"
      class="!-left-[5px] !h-2 !w-2 !border !border-[var(--card-bg)] !bg-[var(--success)]"
    />

    <!-- Exposed output handle on right -->
    <Handle
      type="source"
      :position="Position.Right"
      id="__subsystem_out"
      class="!-right-[5px] !h-2 !w-2 !border !border-[var(--card-bg)] !bg-[var(--accent)]"
    />
  </div>
</template>
