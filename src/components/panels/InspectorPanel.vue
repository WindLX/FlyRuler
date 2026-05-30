<script setup lang="ts">
import { computed } from "vue";
import {
  ArrowRightLeft,
  Box,
  CircleDot,
  Hash,
  Info,
  Layers,
  Route,
  Sigma,
  Tag,
} from "lucide-vue-next";
import { useSystemStore } from "@/stores/systemStore";
import { useI18n } from "vue-i18n";
import type {
  BlockDefinition,
  PortData,
  PortKind,
  SystemProxySpec,
} from "@/types";

const { t } = useI18n();
const systemStore = useSystemStore();

const block = computed(() => systemStore.selectedBlock);
const subsystem = computed(() => systemStore.selectedSubsystem);
const exposedInput = computed(() => systemStore.selectedExposedInput);
const exposedOutput = computed(() => systemStore.selectedExposedOutput);
const selectedKind = computed(() => systemStore.selectedKind);

function specToPort(
  spec: BlockDefinition[keyof BlockDefinition][string],
  kind: PortKind,
): PortData {
  return {
    ...spec,
    kind,
    manifold: "manifold" in spec ? spec.manifold : undefined,
    source: "source" in spec ? spec.source : undefined,
    default: "default" in spec ? spec.default : undefined,
  };
}

const blockPorts = computed<PortData[]>(() => {
  const def = block.value?.definition;
  if (!def) return [];
  return [
    ...Object.values(def.inputs ?? {}).map((p) => specToPort(p, "input")),
    ...Object.values(def.outputs ?? {}).map((p) => specToPort(p, "output")),
    ...Object.values(def.states ?? {}).map((p) => specToPort(p, "state")),
    ...Object.values(def.discrete_states ?? {}).map((p) =>
      specToPort(p, "discrete_state"),
    ),
    ...Object.values(def.params ?? {}).map((p) => specToPort(p, "param")),
  ];
});

type GroupKind = "inputs" | "outputs" | "states" | "discreteStates" | "params";

const portGroups = computed(() => [
  {
    kind: "inputs" as GroupKind,
    tone: "success",
    ports: blockPorts.value.filter((p) => p.kind === "input"),
  },
  {
    kind: "outputs" as GroupKind,
    tone: "accent",
    ports: blockPorts.value.filter((p) => p.kind === "output"),
  },
  {
    kind: "states" as GroupKind,
    tone: "warning",
    ports: blockPorts.value.filter((p) => p.kind === "state"),
  },
  {
    kind: "discreteStates" as GroupKind,
    tone: "warning",
    ports: blockPorts.value.filter((p) => p.kind === "discrete_state"),
  },
  {
    kind: "params" as GroupKind,
    tone: "muted",
    ports: blockPorts.value.filter((p) => p.kind === "param"),
  },
]);

function groupLabel(kind: GroupKind): string {
  const map: Record<GroupKind, string> = {
    inputs: "inspector.inputsHeader",
    outputs: "inspector.outputsHeader",
    states: "inspector.statesXHeader",
    discreteStates: "inspector.discreteStatesXDHeader",
    params: "inspector.paramsHeader",
  };
  return t(map[kind]);
}

const inputs = computed(() => portGroups.value[0].ports);
const outputs = computed(() => portGroups.value[1].ports);
const states = computed(() => portGroups.value[2].ports);
const discreteStates = computed(() => portGroups.value[3].ports);
const params = computed(() => portGroups.value[4].ports);
const configEntries = computed(() => Object.entries(block.value?.config ?? {}));

const exposedInputPorts = computed<PortData[]>(() =>
  (subsystem.value?.exposed_inputs ?? []).map((p) => ({
    ...p,
    kind: "input",
  })),
);
const exposedOutputPorts = computed<PortData[]>(() =>
  (subsystem.value?.exposed_outputs ?? []).map((p) => ({
    ...p,
    kind: "output",
  })),
);

const selectedExposed = computed<SystemProxySpec | null>(
  () => exposedInput.value ?? exposedOutput.value,
);

function formatValue(value: unknown): string {
  if (value === undefined) return "undefined";
  if (value === null) return "null";
  if (typeof value === "string") return value;
  if (typeof value === "number" || typeof value === "boolean") {
    return String(value);
  }
  return JSON.stringify(value, null, 2);
}

function isComplexValue(value: unknown): boolean {
  return Array.isArray(value) || (typeof value === "object" && value !== null);
}

function targetOwner(path: string): string {
  return path.split("::")[0] ?? path;
}

function targetPort(path: string): string {
  return path.split("::")[1] ?? "";
}

function toneClass(tone: string) {
  if (tone === "success") return "bg-(--success)/10 text-(--success)";
  if (tone === "accent") return "bg-(--accent)/10 text-(--accent)";
  if (tone === "warning") return "bg-(--warning)/10 text-(--warning)";
  return "bg-(--text-disabled)/10 text-(--text-muted)";
}

function outputSourceClass(source: PortData["source"]) {
  if (source === "state") {
    return "bg-(--warning)/10 text-(--warning)";
  }
  return "bg-(--success)/10 text-(--success)";
}
</script>

<template>
  <div class="flex h-full min-h-0 flex-col overflow-y-auto">
    <template v-if="block">
      <div
        class="border-b border-(--border-color) bg-(--card-bg-soft) px-4 py-3"
      >
        <div class="flex items-start gap-2">
          <Box class="mt-0.5 h-4 w-4 text-(--accent)" />
          <div class="min-w-0">
            <div class="truncate text-sm font-semibold text-(--text-primary)">
              {{ block.name }}
            </div>
            <div class="mt-1 flex flex-wrap items-center gap-1.5">
              <span
                class="rounded bg-(--accent-soft) px-1.5 py-0.5 text-xs font-medium text-(--accent)"
                >{{ block.type_id }}</span
              >
              <span class="text-xs text-(--text-muted)">
                {{
                  t("inspector.portSummary", {
                    i: inputs.length,
                    o: outputs.length,
                    x: states.length,
                    d: discreteStates.length,
                    p: params.length,
                  })
                }}
              </span>
            </div>
          </div>
        </div>
      </div>

      <section
        v-if="configEntries.length > 0"
        class="border-b border-(--border-color) px-4 py-3"
      >
        <div
          class="mb-2 flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide text-(--text-muted)"
        >
          <Info class="h-3.5 w-3.5" />
          {{ t("inspector.config") }}
        </div>
        <div class="space-y-1.5">
          <div
            v-for="[key, val] in configEntries"
            :key="key"
            class="rounded-md border border-(--border-color) bg-(--card-bg) px-2 py-1.5"
          >
            <div class="mb-1 text-xs font-medium text-(--text-secondary)">
              {{ key }}
            </div>
            <pre
              v-if="isComplexValue(val)"
              class="max-h-36 overflow-auto rounded bg-(--card-bg-soft) p-2 font-mono text-xs text-(--text-secondary)"
              >{{ formatValue(val) }}</pre
            >
            <code v-else class="font-mono text-xs text-(--text-muted)">{{
              formatValue(val)
            }}</code>
          </div>
        </div>
      </section>

      <section
        v-for="group in portGroups"
        :key="group.kind"
        v-show="group.ports.length > 0"
        class="border-b border-(--border-color) px-4 py-3 last:border-b-0"
      >
        <div
          class="mb-2 flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide text-(--text-muted)"
        >
          <ArrowRightLeft
            v-if="group.kind === 'inputs' || group.kind === 'outputs'"
            class="h-3.5 w-3.5"
            :class="
              group.kind === 'inputs' ? 'text-(--success)' : 'text-(--accent)'
            "
          />
          <Sigma
            v-else-if="
              group.kind === 'states' || group.kind === 'discreteStates'
            "
            class="h-3.5 w-3.5 text-(--warning)"
          />
          <Hash v-else class="h-3.5 w-3.5 text-(--text-disabled)" />
          {{ groupLabel(group.kind) }} ({{ group.ports.length }})
        </div>
        <div class="space-y-1.5">
          <div
            v-for="port in group.ports"
            :key="port.name"
            class="rounded-md border border-(--border-color) bg-(--card-bg) px-2 py-1.5"
          >
            <div class="flex min-w-0 flex-wrap items-center gap-1.5">
              <span class="text-sm font-medium text-(--text-primary)">{{
                port.name
              }}</span>
              <span class="font-mono text-xs text-(--text-disabled)">{{
                port.dtype
              }}</span>
              <span class="font-mono text-xs text-(--text-disabled)"
                >[{{ port.dim?.join(",") || "-" }}]</span
              >
              <span v-if="port.unit" class="text-xs text-(--text-muted)">{{
                port.unit
              }}</span>
              <span
                v-if="port.source"
                class="rounded px-1.5 py-0.5 text-[11px]"
                :class="outputSourceClass(port.source)"
                >{{ port.source }}</span
              >
              <span
                v-if="port.manifold"
                class="rounded bg-(--warning)/10 px-1.5 py-0.5 text-[11px] text-(--warning)"
                >{{ port.manifold }}</span
              >
            </div>
            <div
              v-if="port.description"
              class="mt-1 text-xs leading-4 text-(--text-muted)"
            >
              {{ port.description }}
            </div>
            <div v-if="port.default !== undefined" class="mt-1">
              <pre
                v-if="isComplexValue(port.default)"
                class="max-h-36 overflow-auto rounded bg-(--card-bg-soft) p-2 font-mono text-xs text-(--text-secondary)"
                >{{ formatValue(port.default) }}</pre
              >
              <code
                v-else
                class="rounded bg-(--card-bg-soft) px-1.5 py-0.5 font-mono text-xs text-(--text-muted)"
                >= {{ formatValue(port.default) }}</code
              >
            </div>
          </div>
        </div>
      </section>
    </template>

    <template v-else-if="subsystem">
      <div
        class="border-b border-(--border-color) bg-(--card-bg-soft) px-4 py-3"
      >
        <div class="flex items-start gap-2">
          <Layers class="mt-0.5 h-4 w-4 text-(--warning)" />
          <div>
            <div class="text-sm font-semibold text-(--text-primary)">
              {{ subsystem.name }}
            </div>
            <div class="mt-1 text-xs text-(--text-muted)">
              {{
                t("inspector.blocksAndSubsystems", {
                  b: subsystem.blocks.length,
                  s: subsystem.subsystems.length,
                })
              }}
            </div>
          </div>
        </div>
      </div>

      <section class="border-b border-(--border-color) px-4 py-3">
        <div class="grid grid-cols-2 gap-2">
          <div
            class="rounded-md border border-(--border-color) bg-(--card-bg) p-2"
          >
            <div class="text-lg font-semibold text-(--text-primary)">
              {{ subsystem.connections.length }}
            </div>
            <div class="text-xs text-(--text-muted)">
              {{ t("common.connections") }}
            </div>
          </div>
          <div
            class="rounded-md border border-(--border-color) bg-(--card-bg) p-2"
          >
            <div class="text-lg font-semibold text-(--text-primary)">
              {{
                subsystem.exposed_inputs.length +
                subsystem.exposed_outputs.length
              }}
            </div>
            <div class="text-xs text-(--text-muted)">
              {{ t("inspector.exposedPorts") }}
            </div>
          </div>
        </div>
      </section>

      <section class="border-b border-(--border-color) px-4 py-3">
        <div
          class="mb-2 flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide text-(--text-muted)"
        >
          <CircleDot class="h-3.5 w-3.5 text-(--success)" />
          {{ t("overview.exposedInputs") }} ({{ exposedInputPorts.length }})
        </div>
        <div v-if="exposedInputPorts.length > 0" class="space-y-1.5">
          <div
            v-for="port in exposedInputPorts"
            :key="port.name"
            class="rounded-md border border-(--border-color) bg-(--card-bg) px-2 py-1.5"
          >
            <div class="font-medium text-(--text-primary)">{{ port.name }}</div>
            <div class="text-xs text-(--text-muted)">
              {{ port.description || t("inspector.noDescription") }}
            </div>
          </div>
        </div>
        <div
          v-else
          class="rounded-md bg-(--warning)/10 p-2 text-xs text-(--warning)"
        >
          {{ t("inspector.noExposedInputs") }}
        </div>
      </section>

      <section class="border-b border-(--border-color) px-4 py-3">
        <div
          class="mb-2 flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide text-(--text-muted)"
        >
          <CircleDot class="h-3.5 w-3.5 text-(--accent)" />
          {{ t("overview.exposedOutputs") }} ({{ exposedOutputPorts.length }})
        </div>
        <div v-if="exposedOutputPorts.length > 0" class="space-y-1.5">
          <div
            v-for="port in exposedOutputPorts"
            :key="port.name"
            class="rounded-md border border-(--border-color) bg-(--card-bg) px-2 py-1.5"
          >
            <div class="font-medium text-(--text-primary)">{{ port.name }}</div>
            <div class="text-xs text-(--text-muted)">
              {{ port.description || t("inspector.noDescription") }}
            </div>
          </div>
        </div>
        <div
          v-else
          class="rounded-md bg-(--warning)/10 p-2 text-xs text-(--warning)"
        >
          {{ t("inspector.noExposedOutputs") }}
        </div>
      </section>

      <section
        v-if="subsystem.interface_aliases?.length"
        class="border-b border-(--border-color) px-4 py-3"
      >
        <div
          class="mb-2 flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide text-(--text-muted)"
        >
          <Tag class="h-3.5 w-3.5 text-(--info)" />
          {{ t("inspector.interfaceAliases") }} ({{
            subsystem.interface_aliases.length
          }})
        </div>
        <div class="space-y-1.5">
          <div
            v-for="alias in subsystem.interface_aliases"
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

      <section v-if="subsystem.connections.length > 0" class="px-4 py-3">
        <div
          class="mb-2 flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide text-(--text-muted)"
        >
          <Route class="h-3.5 w-3.5" />
          {{ t("common.connections") }}
        </div>
        <div class="space-y-1">
          <div
            v-for="conn in subsystem.connections"
            :key="`${conn.src}->${conn.dst}`"
            class="rounded-md bg-(--card-bg) px-2 py-1 font-mono text-[11px] text-(--text-muted)"
          >
            {{ conn.src }} -> {{ conn.dst }}
          </div>
        </div>
      </section>
    </template>

    <template v-else-if="selectedExposed">
      <div
        class="border-b border-(--border-color) bg-(--card-bg-soft) px-4 py-3"
      >
        <div class="flex items-start gap-2">
          <CircleDot
            class="mt-0.5 h-4 w-4"
            :class="
              selectedKind === 'exposedInput'
                ? 'text-(--success)'
                : 'text-(--accent)'
            "
          />
          <div class="min-w-0">
            <div class="truncate text-sm font-semibold text-(--text-primary)">
              {{ selectedExposed.name }}
            </div>
            <div class="mt-1">
              <span
                class="rounded px-1.5 py-0.5 text-xs font-semibold uppercase"
                :class="
                  selectedKind === 'exposedInput'
                    ? toneClass('success')
                    : toneClass('accent')
                "
                >{{
                  selectedKind === "exposedInput"
                    ? t("inspector.exposedInput")
                    : t("inspector.exposedOutput")
                }}</span
              >
            </div>
          </div>
        </div>
      </div>

      <section class="space-y-2 px-4 py-3">
        <div
          class="rounded-md border border-(--border-color) bg-(--card-bg) p-2"
        >
          <div class="text-xs font-semibold uppercase text-(--text-muted)">
            {{ t("inspector.signal") }}
          </div>
          <div class="mt-1 flex flex-wrap items-center gap-1.5">
            <span class="font-mono text-xs text-(--text-disabled)">{{
              selectedExposed.dtype
            }}</span>
            <span class="font-mono text-xs text-(--text-disabled)"
              >[{{ selectedExposed.dim?.join(",") || "-" }}]</span
            >
            <span
              v-if="selectedExposed.unit"
              class="text-xs text-(--text-muted)"
              >{{ selectedExposed.unit }}</span
            >
          </div>
          <div
            v-if="selectedExposed.description"
            class="mt-2 text-xs leading-4 text-(--text-muted)"
          >
            {{ selectedExposed.description }}
          </div>
        </div>

        <div
          class="rounded-md border border-(--border-color) bg-(--card-bg) p-2"
        >
          <div class="text-xs font-semibold uppercase text-(--text-muted)">
            {{ t("inspector.target") }}
          </div>
          <div class="mt-1 font-mono text-xs text-(--text-secondary)">
            {{ selectedExposed.target_port_path }}
          </div>
          <div class="mt-2 flex gap-1.5 text-xs">
            <span class="rounded bg-(--card-bg-soft) px-1.5 py-0.5">{{
              targetOwner(selectedExposed.target_port_path)
            }}</span>
            <span
              v-if="targetPort(selectedExposed.target_port_path)"
              class="rounded bg-(--card-bg-soft) px-1.5 py-0.5"
              >{{ targetPort(selectedExposed.target_port_path) }}</span
            >
          </div>
        </div>
      </section>
    </template>

    <div
      v-else
      class="flex flex-1 flex-col items-center justify-center gap-2 px-4 py-12 text-center text-(--text-muted)"
    >
      <Box class="h-10 w-10 opacity-30" />
      <div class="text-sm font-medium">{{ t("inspector.noSelection") }}</div>
      <div class="text-xs">{{ t("inspector.noSelectionHint") }}</div>
    </div>
  </div>
</template>
