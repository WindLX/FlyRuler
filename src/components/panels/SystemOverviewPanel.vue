<script setup lang="ts">
import { computed } from "vue";
import { ArrowRight, Box, Layers, Plug } from "lucide-vue-next";
import { useSystemStore } from "@/stores/systemStore";

const systemStore = useSystemStore();

const sys = computed(() => systemStore.currentSystem);
const stats = computed(() => {
  const s = sys.value;
  if (!s) return null;
  return {
    blocks: s.blocks.length,
    subsystems: s.subsystems.length,
    connections: s.connections.length,
    inputs: s.exposed_inputs.length,
    outputs: s.exposed_outputs.length,
  };
});

function focusNode(name: string) {
  systemStore.selectNode(name);
}

function enterSubsystem(name: string) {
  systemStore.enterSubsystem(name);
}
</script>

<template>
  <div class="flex h-full flex-col gap-3 overflow-auto p-3">
    <div v-if="stats" class="grid grid-cols-2 gap-2">
      <div
        class="rounded-md bg-(--card-bg) border border-(--border-color) p-2 text-center"
      >
        <div class="text-lg font-semibold text-(--text-primary)">
          {{ stats.blocks }}
        </div>
        <div class="text-xs text-(--text-muted)">Blocks</div>
      </div>
      <div
        class="rounded-md bg-(--card-bg) border border-(--border-color) p-2 text-center"
      >
        <div class="text-lg font-semibold text-(--text-primary)">
          {{ stats.subsystems }}
        </div>
        <div class="text-xs text-(--text-muted)">Subsystems</div>
      </div>
      <div
        class="rounded-md bg-(--card-bg) border border-(--border-color) p-2 text-center"
      >
        <div class="text-lg font-semibold text-(--text-primary)">
          {{ stats.connections }}
        </div>
        <div class="text-xs text-(--text-muted)">Connections</div>
      </div>
      <div
        class="rounded-md bg-(--card-bg) border border-(--border-color) p-2 text-center"
      >
        <div class="text-lg font-semibold text-(--text-primary)">
          {{ stats.inputs + stats.outputs }}
        </div>
        <div class="text-xs text-(--text-muted)">Ports</div>
      </div>
    </div>

    <div
      v-if="sys && sys.exposed_inputs.length > 0"
      class="flex flex-col gap-1"
    >
      <h3
        class="text-xs font-semibold uppercase tracking-wide text-(--text-muted)"
      >
        Exposed Inputs
      </h3>
      <div
        v-for="inp in sys.exposed_inputs"
        :key="inp.name"
        class="flex items-center gap-2 rounded-md bg-(--card-bg-soft) px-2 py-1.5 text-sm text-(--text-secondary) cursor-pointer hover:bg-(--panel-muted)"
        @click="focusNode(`__in_${inp.name}`)"
      >
        <Plug class="h-3.5 w-3.5 text-(--success)" />
        {{ inp.name }}
      </div>
    </div>

    <div
      v-if="sys && sys.exposed_outputs.length > 0"
      class="flex flex-col gap-1"
    >
      <h3
        class="text-xs font-semibold uppercase tracking-wide text-(--text-muted)"
      >
        Exposed Outputs
      </h3>
      <div
        v-for="out in sys.exposed_outputs"
        :key="out.name"
        class="flex items-center gap-2 rounded-md bg-(--card-bg-soft) px-2 py-1.5 text-sm text-(--text-secondary) cursor-pointer hover:bg-(--panel-muted)"
        @click="focusNode(`__out_${out.name}`)"
      >
        <Plug class="h-3.5 w-3.5 text-(--accent)" />
        {{ out.name }}
      </div>
    </div>

    <div v-if="sys && sys.subsystems.length > 0" class="flex flex-col gap-1">
      <h3
        class="text-xs font-semibold uppercase tracking-wide text-(--text-muted)"
      >
        Subsystems
      </h3>
      <div
        v-for="sub in sys.subsystems"
        :key="sub.name"
        class="flex items-center justify-between rounded-md bg-(--card-bg-soft) px-2 py-1.5 text-sm text-(--text-secondary) cursor-pointer hover:bg-(--panel-muted)"
        @click="enterSubsystem(sub.name)"
      >
        <div class="flex items-center gap-2">
          <Layers class="h-3.5 w-3.5 text-(--warning)" />
          {{ sub.name }}
        </div>
        <ArrowRight class="h-3.5 w-3.5 text-(--text-disabled)" />
      </div>
    </div>

    <div v-if="sys && sys.blocks.length > 0" class="flex flex-col gap-1">
      <h3
        class="text-xs font-semibold uppercase tracking-wide text-(--text-muted)"
      >
        Blocks
      </h3>
      <div
        v-for="block in sys.blocks"
        :key="block.name"
        class="flex items-center gap-2 rounded-md bg-(--card-bg-soft) px-2 py-1.5 text-sm text-(--text-secondary) cursor-pointer hover:bg-(--panel-muted)"
        @click="focusNode(block.name)"
      >
        <Box class="h-3.5 w-3.5 text-(--text-muted)" />
        <span class="font-medium">{{ block.name }}</span>
        <span class="text-xs text-(--text-disabled)"
          >({{ block.type_id }})</span
        >
      </div>
    </div>
  </div>
</template>
