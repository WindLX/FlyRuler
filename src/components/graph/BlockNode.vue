<script setup lang="ts">
import { computed } from "vue";
import { Handle, Position } from "@vue-flow/core";
import type { GraphNode } from "@/types";

const props = defineProps<{
  data: GraphNode["data"];
}>();

const inputs = computed(
  () => props.data.ports?.filter((p) => p.kind === "input") ?? [],
);
const outputs = computed(
  () => props.data.ports?.filter((p) => p.kind === "output") ?? [],
);
const states = computed(
  () =>
    props.data.ports?.filter(
      (p) => p.kind === "state" || p.kind === "discrete_state",
    ) ?? [],
);
const params = computed(
  () => props.data.ports?.filter((p) => p.kind === "param") ?? [],
);

const height = computed(() => {
  const base = 48;
  const perPort = 18;
  const totalPorts =
    inputs.value.length +
    outputs.value.length +
    states.value.length +
    params.value.length;
  return base + totalPorts * perPort;
});
</script>

<template>
  <div
    class="relative rounded-md border border-(--border-color) bg-(--card-bg) shadow-sm"
    :style="{ minWidth: '160px', minHeight: `${height}px` }"
  >
    <!-- Header -->
    <div class="border-b border-(--border-color) px-3 py-2">
      <div class="text-xs font-semibold text-(--text-primary) truncate">
        {{ data.name }}
      </div>
      <div class="text-[10px] text-[var(--text-muted)] truncate">
        {{ data.typeId }}
      </div>
    </div>

    <!-- Ports area -->
    <div class="relative px-3 py-1.5">
      <!-- Input handles -->
      <div
        v-for="(port, idx) in inputs"
        :key="port.name"
        class="flex items-center gap-1.5 text-[11px] text-[var(--text-secondary)]"
        :style="{ marginBottom: idx < inputs.length - 1 ? '2px' : '0' }"
      >
        <Handle
          type="target"
          :position="Position.Left"
          :id="port.name"
          class="!-left-[5px] !h-2 !w-2 !border !border-[var(--card-bg)] !bg-[var(--success)]"
        />
        <span
          class="truncate"
          :title="`${port.name} [${port.dtype}] [${port.dim.join(',')}]`"
        >
          {{ port.name }}
        </span>
      </div>

      <!-- State handles (top) -->
      <div v-for="port in states" :key="port.name">
        <Handle
          type="target"
          :position="Position.Top"
          :id="port.name"
          class="!-top-[5px] !h-2 !w-2 !border !border-[var(--card-bg)] !bg-[var(--warning)]"
        />
      </div>

      <!-- Param handles (bottom) -->
      <div v-for="port in params" :key="port.name">
        <Handle
          type="target"
          :position="Position.Bottom"
          :id="port.name"
          class="!-bottom-[5px] !h-2 !w-2 !border !border-[var(--card-bg)] !bg-[var(--text-disabled)]"
        />
      </div>

      <!-- Output handles -->
      <div
        v-for="(port, idx) in outputs"
        :key="port.name"
        class="flex items-center justify-end gap-1.5 text-[11px] text-[var(--text-secondary)]"
        :style="{ marginBottom: idx < outputs.length - 1 ? '2px' : '0' }"
      >
        <span
          class="truncate"
          :title="`${port.name} [${port.dtype}] [${port.dim.join(',')}]`"
        >
          {{ port.name }}
        </span>
        <Handle
          type="source"
          :position="Position.Right"
          :id="port.name"
          class="!-right-[5px] !h-2 !w-2 !border !border-[var(--card-bg)] !bg-[var(--accent)]"
        />
      </div>
    </div>
  </div>
</template>
