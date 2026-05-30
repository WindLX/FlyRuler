<script setup lang="ts">
import { computed } from "vue";
import { Box, Layers } from "lucide-vue-next";
import { useSystemStore } from "@/stores/systemStore";
import type { PortData, PortKind } from "@/types";

const systemStore = useSystemStore();

const block = computed(() => systemStore.selectedBlock);
const subsystem = computed(() => systemStore.selectedSubsystem);

const blockPorts = computed<PortData[]>(() => {
  const def = block.value?.definition;
  if (!def) return [];
  const ports: PortData[] = [];
  for (const s of Object.values(def.inputs ?? {}))
    ports.push({ ...s, kind: "input" as PortKind, manifold: undefined });
  for (const s of Object.values(def.outputs ?? {}))
    ports.push({ ...s, kind: "output" as PortKind, manifold: undefined });
  for (const s of Object.values(def.states ?? {}))
    ports.push({ ...s, kind: "state" as PortKind, manifold: s.manifold });
  for (const s of Object.values(def.discrete_states ?? {}))
    ports.push({
      ...s,
      kind: "discrete_state" as PortKind,
      manifold: undefined,
    });
  for (const s of Object.values(def.params ?? {}))
    ports.push({ ...s, kind: "param" as PortKind, manifold: undefined });
  return ports;
});

const kindColor: Record<PortKind, string> = {
  input: "text-[var(--success)]",
  output: "text-[var(--accent)]",
  state: "text-[var(--warning)]",
  discrete_state: "text-[var(--warning)]",
  param: "text-[var(--text-disabled)]",
};

const kindLabel: Record<PortKind, string> = {
  input: "IN",
  output: "OUT",
  state: "X",
  discrete_state: "XD",
  param: "P",
};
</script>

<template>
  <div class="flex h-full flex-col gap-3 overflow-auto p-3">
    <!-- Block inspector -->
    <template v-if="block">
      <div class="flex items-center gap-2">
        <Box class="h-4 w-4 text-(--accent)" />
        <div class="text-sm font-semibold text-(--text-primary)">
          {{ block.name }}
        </div>
      </div>

      <div class="text-xs text-(--text-muted)">{{ block.type_id }}</div>

      <!-- Config -->
      <div
        v-if="Object.keys(block.config).length > 0"
        class="flex flex-col gap-1"
      >
        <h3
          class="text-xs font-semibold uppercase tracking-wide text-(--text-muted)"
        >
          Config
        </h3>
        <div
          class="rounded-md border border-(--border-color) bg-(--card-bg-soft)"
        >
          <div
            v-for="[key, val] in Object.entries(block.config)"
            :key="key"
            class="flex items-center justify-between px-2 py-1.5 text-sm border-b border-(--border-color) last:border-0"
          >
            <span class="text-(--text-secondary)">{{ key }}</span>
            <span class="font-mono text-xs text-(--text-muted)">{{
              JSON.stringify(val)
            }}</span>
          </div>
        </div>
      </div>

      <!-- Ports -->
      <div v-if="blockPorts.length > 0" class="flex flex-col gap-1">
        <h3
          class="text-xs font-semibold uppercase tracking-wide text-(--text-muted)"
        >
          Ports
        </h3>
        <div class="flex flex-col gap-1">
          <div
            v-for="port in blockPorts"
            :key="`${port.kind}_${port.name}`"
            class="flex items-center gap-2 rounded-md border border-(--border-color) bg-(--card-bg-soft) px-2 py-1.5"
          >
            <span
              class="rounded px-1 py-0.5 text-[10px] font-bold"
              :class="kindColor[port.kind as PortKind]"
            >
              {{ kindLabel[port.kind as PortKind] }}
            </span>
            <span class="text-sm text-(--text-primary)">{{ port.name }}</span>
            <span class="ml-auto font-mono text-[10px] text-(--text-disabled)">
              {{ port.dtype }}</span
            >
            <span class="font-mono text-[10px] text-(--text-disabled)">
              [{{ port.dim.join(",") }}]</span
            >
          </div>
        </div>
      </div>
    </template>

    <!-- Subsystem inspector -->
    <template v-else-if="subsystem">
      <div class="flex items-center gap-2">
        <Layers class="h-4 w-4 text-(--warning)" />
        <div class="text-sm font-semibold text-(--text-primary)">
          {{ subsystem.name }}
        </div>
      </div>

      <div
        class="rounded-md border border-(--border-color) bg-(--card-bg-soft) p-2"
      >
        <div class="flex items-center justify-between text-sm">
          <span class="text-(--text-secondary)">Blocks</span>
          <span class="font-mono text-(--text-muted)">{{
            subsystem.blocks.length
          }}</span>
        </div>
        <div class="flex items-center justify-between text-sm">
          <span class="text-(--text-secondary)">Subsystems</span>
          <span class="font-mono text-(--text-muted)">{{
            subsystem.subsystems.length
          }}</span>
        </div>
        <div class="flex items-center justify-between text-sm">
          <span class="text-(--text-secondary)">Connections</span>
          <span class="font-mono text-(--text-muted)">{{
            subsystem.connections.length
          }}</span>
        </div>
        <div class="flex items-center justify-between text-sm">
          <span class="text-(--text-secondary)">Exposed Inputs</span>
          <span class="font-mono text-(--text-muted)">{{
            subsystem.exposed_inputs.length
          }}</span>
        </div>
        <div class="flex items-center justify-between text-sm">
          <span class="text-(--text-secondary)">Exposed Outputs</span>
          <span class="font-mono text-(--text-muted)">{{
            subsystem.exposed_outputs.length
          }}</span>
        </div>
      </div>
    </template>

    <!-- Empty state -->
    <div
      v-else
      class="flex flex-col items-center justify-center gap-2 py-8 text-(--text-muted)"
    >
      <Box class="h-8 w-8 opacity-40" />
      <div class="text-sm font-medium">No block selected</div>
      <div class="text-xs">Click a block or subsystem in the diagram</div>
    </div>
  </div>
</template>
