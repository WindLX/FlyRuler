<script setup lang="ts">
import { computed } from "vue";
import { Handle, Position } from "@vue-flow/core";
import type { GraphNode } from "@/types";
import { previewDefaultValue } from "@/utils/payload";

const props = defineProps<{
  data: GraphNode["data"];
  selected?: boolean;
}>();

const inputs = computed(
  () => props.data.ports?.filter((p) => p.kind === "input") ?? [],
);
const outputs = computed(
  () => props.data.ports?.filter((p) => p.kind === "output") ?? [],
);
const states = computed(
  () => props.data.ports?.filter((p) => p.kind === "state") ?? [],
);
const discreteStates = computed(
  () => props.data.ports?.filter((p) => p.kind === "discrete_state") ?? [],
);
const params = computed(
  () => props.data.ports?.filter((p) => p.kind === "param") ?? [],
);
</script>

<template>
  <div
    class="w-50 cursor-pointer rounded-lg border bg-(--card-bg) shadow-(--shadow-soft) transition-all hover:shadow-(--shadow-elevated)"
    :class="
      selected
        ? 'border-(--accent) ring-2 ring-(--accent-soft)'
        : 'border-(--border-color)'
    "
  >
    <!-- Header -->
    <div
      class="rounded-t-lg border-b border-(--border-color) bg-(--card-bg-soft) px-3 py-2"
    >
      <span
        class="rounded px-1.5 py-0.5 text-[10px] font-semibold uppercase tracking-wide bg-(--accent-soft) text-(--accent)"
      >
        {{ data.typeId }}
      </span>
      <div class="mt-1 text-xs font-semibold text-(--text-primary) truncate">
        {{ data.name }}
      </div>
    </div>

    <div class="px-2 py-1.5 space-y-0.5">
      <!-- Inputs with handles (left) -->
      <div
        v-for="port in inputs"
        :key="port.name"
        class="relative flex items-center gap-1.5 py-0.5 text-[11px] justify-start"
      >
        <Handle
          :id="port.name"
          type="target"
          :position="Position.Left"
          class="-left-2! h-2! w-2! rounded-full! bg-(--success)! shadow-(--shadow-elevated)!"
        />
        <span
          class="rounded px-1 py-px text-[10px] font-semibold text-(--success) bg-(--success)/10 shrink-0"
          >IN</span
        >
        <span class="text-(--text-secondary) truncate">{{ port.name }}</span>
        <span class="font-mono text-[10px] text-(--text-disabled) shrink-0"
          >[{{ port.dim?.join(",") || "-" }}]</span
        >
      </div>

      <!-- Outputs with handles (right) -->
      <div
        v-for="port in outputs"
        :key="port.name"
        class="relative flex items-center justify-end gap-1.5 py-0.5 text-[11px]"
      >
        <span class="font-mono text-[10px] text-(--text-disabled) shrink-0"
          >[{{ port.dim?.join(",") || "-" }}]</span
        >
        <span class="text-(--text-secondary) truncate">{{ port.name }}</span>
        <span
          class="rounded px-1 py-px text-[10px] font-semibold text-(--accent) bg-(--accent)/10 shrink-0"
          >OUT</span
        >
        <Handle
          :id="port.name"
          type="source"
          :position="Position.Right"
          class="-right-2! h-2! w-2! rounded-full! bg-(--accent)! shadow-(--shadow-elevated)!"
        />
      </div>

      <!-- Separator if we have both connectable and non-connectable ports -->
      <div
        v-if="
          (states.length > 0 ||
            discreteStates.length > 0 ||
            params.length > 0) &&
          (inputs.length > 0 || outputs.length > 0)
        "
        class="my-1 border-t border-(--border-color)"
      />

      <!-- States (info only, no handles) -->
      <div
        v-for="port in states"
        :key="port.name"
        class="flex items-center gap-1.5 px-2 py-0.5 text-[10px]"
      >
        <span
          class="rounded px-1 py-px text-[10px] font-semibold text-(--warning) bg-(--warning)/10 shrink-0"
        >
          {{ port.kind === "discrete_state" ? "XD" : "X" }}
        </span>
        <span class="text-(--text-muted) truncate flex-1">{{ port.name }}</span>
        <span class="font-mono text-[9px] text-(--text-disabled) shrink-0"
          >[{{ port.dim?.join(",") || "-" }}]</span
        >
        <span
          v-if="port.manifold"
          class="font-mono text-[9px] text-(--warning)/70 shrink-0"
          >{{ port.manifold }}</span
        >
      </div>

      <!-- Discrete states (info only, no handles) -->
      <div
        v-for="port in discreteStates"
        :key="port.name"
        class="flex items-center gap-1.5 px-2 py-0.5 text-[10px]"
      >
        <span
          class="shrink-0 rounded bg-(--warning)/10 px-1 py-px text-[10px] font-semibold text-(--warning)"
        >
          XD
        </span>
        <span class="flex-1 truncate text-(--text-muted)">{{ port.name }}</span>
        <span class="shrink-0 font-mono text-[9px] text-(--text-disabled)"
          >[{{ port.dim?.join(",") || "-" }}]</span
        >
      </div>

      <!-- Params (info only, no handles) -->
      <div
        v-for="port in params"
        :key="port.name"
        class="flex items-center gap-1.5 px-2 py-0.5 text-[10px]"
      >
        <span
          class="rounded px-1 py-px text-[10px] font-semibold text-(--text-disabled) bg-(--text-disabled)/10 shrink-0"
          >P</span
        >
        <span class="text-(--text-muted) truncate flex-1">{{ port.name }}</span>
        <span class="font-mono text-[9px] text-(--text-disabled) shrink-0"
          >[{{ port.dim?.join(",") || "-" }}]</span
        >
        <span
          v-if="port.default_value !== undefined"
          class="font-mono text-[9px] text-(--text-muted) truncate"
          >={{ previewDefaultValue(port.default_value) }}</span
        >
      </div>
    </div>
  </div>
</template>
