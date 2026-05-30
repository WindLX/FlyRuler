<script setup lang="ts">
import { computed } from "vue";
import {
  ArrowLeft,
  ArrowRight,
  Box,
  CircleDot,
  Layers,
  Route,
  Tag,
} from "lucide-vue-next";
import { useSystemStore } from "@/stores/systemStore";
import { useI18n } from "vue-i18n";

const { t } = useI18n();
const systemStore = useSystemStore();

const sys = computed(() => systemStore.currentSystem);
const selectedId = computed(() => systemStore.selectedNodeId);
const hasParent = computed(() => systemStore.pathStack.length > 0);
const stats = computed(() => {
  const s = sys.value;
  if (!s) return null;
  return {
    blocks: s.blocks.length,
    subsystems: s.subsystems.length,
    connections: s.connections.length,
    ports: s.exposed_inputs.length + s.exposed_outputs.length,
  };
});

function selectNode(name: string) {
  systemStore.selectNode(name);
}

function enterSubsystem(name: string) {
  systemStore.enterSubsystem(name);
}

function goBack() {
  systemStore.navigateToLevel(systemStore.pathStack.length - 1);
}

function rowClass(id: string) {
  return selectedId.value === id
    ? "border-(--accent) bg-(--accent-soft) text-(--accent)"
    : "border-transparent bg-(--card-bg) text-(--text-secondary) hover:border-(--border-color) hover:bg-(--card-bg-soft)";
}
</script>

<template>
  <div class="flex h-full min-h-0 flex-col overflow-y-auto p-3">
    <div class="mb-3">
      <div
        class="text-xs font-semibold uppercase tracking-wide text-(--text-muted)"
      >
        {{ t("common.system") }}
      </div>
      <div class="mt-1 truncate text-sm font-semibold text-(--text-primary)">
        {{ sys?.name ?? t("overview.noSystem") }}
      </div>
    </div>

    <button
      v-if="hasParent"
      class="mb-3 flex w-full items-center gap-1.5 rounded-md border border-(--border-color) bg-(--card-bg) px-2 py-1.5 text-sm text-(--text-secondary) transition-colors hover:border-(--accent) hover:text-(--accent)"
      @click="goBack"
    >
      <ArrowLeft class="h-3.5 w-3.5" />
      {{ t("overview.backToParent") }}
    </button>

    <div v-if="stats" class="mb-4 grid grid-cols-2 gap-2">
      <div
        v-for="[label, value] in Object.entries(stats)"
        :key="label"
        class="rounded-md border border-(--border-color) bg-(--card-bg) p-2"
      >
        <div class="text-lg font-semibold text-(--text-primary)">
          {{ value }}
        </div>
        <div class="capitalize text-xs text-(--text-muted)">
          {{ t(`common.${label}`) }}
        </div>
      </div>
    </div>

    <section v-if="sys && sys.exposed_inputs.length > 0" class="mb-4">
      <div
        class="mb-1.5 flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide text-(--text-muted)"
      >
        <CircleDot class="h-3.5 w-3.5 text-(--success)" />
        {{ t("overview.exposedInputs") }}
      </div>
      <div class="space-y-1">
        <button
          v-for="inp in sys.exposed_inputs"
          :key="inp.name"
          class="flex w-full min-w-0 items-center gap-2 rounded-md border px-2 py-1.5 text-left text-sm transition-colors"
          :class="rowClass(`__in_${inp.name}`)"
          @click="selectNode(`__in_${inp.name}`)"
        >
          <span
            class="shrink-0 rounded bg-(--success)/10 px-1 py-px text-[10px] font-semibold text-(--success)"
            >IN</span
          >
          <span class="min-w-0 flex-1 truncate font-medium">{{
            inp.name
          }}</span>
        </button>
      </div>
    </section>

    <section v-if="sys && sys.exposed_outputs.length > 0" class="mb-4">
      <div
        class="mb-1.5 flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide text-(--text-muted)"
      >
        <CircleDot class="h-3.5 w-3.5 text-(--accent)" />
        {{ t("overview.exposedOutputs") }}
      </div>
      <div class="space-y-1">
        <button
          v-for="out in sys.exposed_outputs"
          :key="out.name"
          class="flex w-full min-w-0 items-center gap-2 rounded-md border px-2 py-1.5 text-left text-sm transition-colors"
          :class="rowClass(`__out_${out.name}`)"
          @click="selectNode(`__out_${out.name}`)"
        >
          <span
            class="shrink-0 rounded bg-(--accent)/10 px-1 py-px text-[10px] font-semibold text-(--accent)"
            >OUT</span
          >
          <span class="min-w-0 flex-1 truncate font-medium">{{
            out.name
          }}</span>
        </button>
      </div>
    </section>

    <section v-if="sys?.interface_aliases?.length" class="mb-4">
      <div
        class="mb-1.5 flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide text-(--text-muted)"
      >
        <Tag class="h-3.5 w-3.5 text-(--info)" />
        {{ t("overview.interfaceAliases") }}
      </div>
      <div class="space-y-1">
        <div
          v-for="alias in sys.interface_aliases"
          :key="alias.name"
          class="rounded-md border border-(--border-color) bg-(--card-bg) px-2 py-1.5"
        >
          <div class="text-sm font-medium text-(--text-primary)">
            {{ alias.name }}
          </div>
          <div class="mt-0.5 space-y-0.5">
            <div
              v-for="(p, idx) in alias.port_paths"
              :key="idx"
              class="truncate font-mono text-[11px] text-(--text-disabled)"
            >
              {{ p }}
            </div>
          </div>
        </div>
      </div>
    </section>

    <section v-if="sys && sys.subsystems.length > 0" class="mb-4">
      <div
        class="mb-1.5 flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide text-(--text-muted)"
      >
        <Layers class="h-3.5 w-3.5 text-(--warning)" />
        {{ t("common.subsystems") }}
      </div>
      <div class="space-y-1">
        <div
          v-for="sub in sys.subsystems"
          :key="sub.name"
          class="group flex min-w-0 cursor-pointer items-center gap-2 rounded-md border px-2 py-1.5 text-sm transition-colors"
          :class="rowClass(sub.name)"
          @click="selectNode(sub.name)"
          @dblclick="enterSubsystem(sub.name)"
        >
          <Layers class="h-3.5 w-3.5 shrink-0 text-(--warning)" />
          <div class="min-w-0 flex-1">
            <div class="truncate font-medium">{{ sub.name }}</div>
            <div class="text-xs text-(--text-muted)">
              {{
                t("overview.blocksAndPorts", {
                  b: sub.blocks.length,
                  p: sub.exposed_inputs.length + sub.exposed_outputs.length,
                })
              }}
            </div>
          </div>
          <button
            class="rounded p-1 text-(--text-disabled) hover:bg-(--panel-muted) hover:text-(--text-secondary)"
            title="Enter subsystem"
            @click.stop="enterSubsystem(sub.name)"
          >
            <ArrowRight class="h-3.5 w-3.5" />
          </button>
        </div>
      </div>
    </section>

    <section v-if="sys && sys.blocks.length > 0" class="mb-4">
      <div
        class="mb-1.5 flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide text-(--text-muted)"
      >
        <Box class="h-3.5 w-3.5 text-(--text-muted)" />
        {{ t("common.blocks") }}
      </div>
      <div class="space-y-1">
        <button
          v-for="block in sys.blocks"
          :key="block.name"
          class="flex w-full min-w-0 items-center gap-2 rounded-md border px-2 py-1.5 text-left text-sm transition-colors"
          :class="rowClass(block.name)"
          @click="selectNode(block.name)"
        >
          <Box class="h-3.5 w-3.5 shrink-0 text-(--accent)" />
          <span class="min-w-0 flex-1 truncate font-medium">{{
            block.name
          }}</span>
          <span class="shrink-0 truncate text-xs text-(--text-disabled)">{{
            block.type_id
          }}</span>
        </button>
      </div>
    </section>

    <section v-if="sys && sys.connections.length > 0">
      <div
        class="mb-1.5 flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide text-(--text-muted)"
      >
        <Route class="h-3.5 w-3.5" />
        {{ t("common.connections") }}
      </div>
      <div class="rounded-md border border-(--border-color) bg-(--card-bg) p-2">
        <div class="text-sm font-semibold text-(--text-primary)">
          {{ sys.connections.length }}
        </div>
        <div class="text-xs text-(--text-muted)">
          {{ t("overview.activeLinks") }}
        </div>
      </div>
    </section>
  </div>
</template>
