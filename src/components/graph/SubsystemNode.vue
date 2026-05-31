<script setup lang="ts">
import { computed } from "vue";
import { Handle, Position } from "@vue-flow/core";
import type { GraphNode } from "@/types";

const props = defineProps<{
  data: GraphNode["data"];
  selected?: boolean;
}>();

const emit = defineEmits<{
  (e: "enter"): void;
}>();

function onDoubleClick() {
  emit("enter");
}

const inputs = computed(
  () => props.data.ports?.filter((p) => p.kind === "input") ?? [],
);
const outputs = computed(
  () => props.data.ports?.filter((p) => p.kind === "output") ?? [],
);
</script>

<template>
  <div
    class="w-50 cursor-pointer overflow-hidden rounded-lg border bg-(--card-bg) shadow-(--shadow-soft) transition-all hover:shadow-(--shadow-elevated)"
    :class="
      selected
        ? 'border-(--accent) ring-2 ring-(--accent-soft)'
        : 'border-(--border-color)'
    "
    @dblclick="onDoubleClick"
  >
    <div
      class="rounded-t-lg border-b border-(--border-color) bg-(--card-bg-soft) px-3 py-2"
    >
      <span
        class="rounded bg-(--warning)/15 px-1.5 py-0.5 text-[10px] font-semibold uppercase tracking-wide text-(--warning)"
        >SUB</span
      >
      <div class="mt-1 truncate text-xs font-semibold text-(--text-primary)">
        {{ data.name }}
      </div>
      <div class="mt-1 text-[10px] text-(--text-muted)">
        {{ data.blockCount }} blocks, {{ data.subsystemCount }} subs
      </div>
    </div>

    <div class="space-y-0.5 px-2 py-1.5">
      <div
        v-for="port in inputs"
        :key="port.name"
        class="relative flex items-center justify-start gap-1.5 py-0.5 text-[11px]"
      >
        <Handle
          type="target"
          :position="Position.Left"
          :id="port.name"
          class="-left-2! h-2! w-2! rounded-full! bg-(--success)! shadow-(--shadow-elevated)!"
        />
        <span
          class="shrink-0 rounded bg-(--success)/10 px-1 py-px text-[10px] font-semibold text-(--success)"
          >IN</span
        >
        <span class="truncate text-(--text-secondary)">{{ port.name }}</span>
        <span class="shrink-0 font-mono text-[10px] text-(--text-disabled)"
          >[{{ port.dim?.join(",") || "-" }}]</span
        >
      </div>

      <div
        v-for="port in outputs"
        :key="port.name"
        class="relative flex items-center justify-end gap-1.5 py-0.5 text-[11px]"
      >
        <span class="shrink-0 font-mono text-[10px] text-(--text-disabled)"
          >[{{ port.dim?.join(",") || "-" }}]</span
        >
        <span class="truncate text-(--text-secondary)">{{ port.name }}</span>
        <span
          class="shrink-0 rounded bg-(--accent)/10 px-1 py-px text-[10px] font-semibold text-(--accent)"
          >OUT</span
        >
        <Handle
          type="source"
          :position="Position.Right"
          :id="port.name"
          class="-right-2! h-2! w-2! rounded-full! bg-(--accent)! shadow-(--shadow-elevated)!"
        />
      </div>

      <div
        v-if="inputs.length === 0 && outputs.length === 0"
        class="py-0.5 text-xs text-(--text-muted)"
      >
        No exposed ports
      </div>
    </div>
  </div>
</template>
