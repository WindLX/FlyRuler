<script setup lang="ts">
// 本文件职责：左侧系统概览，列出当前层级的块、子系统与变量统计。
import { computed } from 'vue'
import { ArrowLeft, Box, ChevronRight, CircleDot, Layers, Route } from 'lucide-vue-next'
import { useSystemStore } from '@/stores/systemStore'
import { previewDefaultValue } from '@/utils/payload'
import { useI18n } from 'vue-i18n'
import type { BlockData, PortDecl } from '@/types'
import { leafName } from '@/utils/path'

/** 概览列表使用的块视图：在块数据上附带路径与三类变量的明细列表。 */
type OverviewBlock = BlockData & {
  path: string
  statesList: PortDecl[]
  discreteStatesList: PortDecl[]
  paramsList: PortDecl[]
}

/** 概览面板支持的变量类别。 */
type VariableKind = 'state' | 'discrete_state' | 'param'

const { t } = useI18n()
const systemStore = useSystemStore()

const sys = computed(() => systemStore.currentSystem)
const selectedId = computed(() => systemStore.selectedNodeId)
const hasParent = computed(() => systemStore.pathStack.length > 0)
const stats = computed(() => {
  const s = sys.value
  if (!s) return null
  return {
    blocks: Object.keys(s.blocks).length,
    connections: s.connections.length,
    ports: s.system_inputs.length + s.system_outputs.length,
  }
})
const blockEntries = computed<OverviewBlock[]>(() => {
  const s = sys.value
  if (!s) return []
  return Object.entries(s.blocks).map(([path, block]) => ({
    ...block,
    path,
    statesList: Object.values(block.states ?? {}),
    discreteStatesList: Object.values(block.discrete_states ?? {}),
    paramsList: Object.values(block.params ?? {}),
  }))
})
const subsystemEntries = computed(() =>
  (sys.value?.subsystems ?? []).map((subsystem) => {
    const path =
      subsystem.system_inputs[0]?.path.split('::')[0] ??
      subsystem.system_outputs[0]?.path.split('::')[0] ??
      subsystem.name
    return { name: leafName(path), path }
  }),
)

function selectNode(name: string) {
  systemStore.selectNode(name)
}

function goBack() {
  systemStore.navigateToLevel(systemStore.pathStack.length - 1)
}

function enterSubsystem(path: string) {
  systemStore.enterSubsystem(path)
}

function rowClass(id: string) {
  return selectedId.value === id
    ? 'border-(--accent) bg-(--accent-soft) text-(--accent)'
    : 'border-transparent bg-(--card-bg) text-(--text-secondary) hover:border-(--border-color) hover:bg-(--card-bg-soft)'
}

function variableBadge(kind: VariableKind) {
  if (kind === 'state') return 'X'
  if (kind === 'discrete_state') return 'XD'
  return 'P'
}

function variableBadgeClass(kind: VariableKind) {
  if (kind === 'param') {
    return 'bg-(--text-disabled)/10 text-(--text-disabled)'
  }
  return 'bg-(--warning)/10 text-(--warning)'
}

function dimText(dim: number[] | undefined) {
  return `[${dim?.join(',') || '-'}]`
}

function hasVariables(block: OverviewBlock) {
  return (
    block.statesList.length > 0 ||
    block.discreteStatesList.length > 0 ||
    block.paramsList.length > 0
  )
}

function defaultPreview(value: unknown) {
  return previewDefaultValue(value)
}
</script>

<template>
  <div class="flex h-full min-h-0 flex-col overflow-y-auto p-3">
    <div class="mb-3">
      <div class="text-xs font-semibold tracking-wide text-(--text-muted) uppercase">
        {{ t('common.system') }}
      </div>
      <div class="mt-1 truncate text-sm font-semibold text-(--text-primary)">
        {{ sys ? leafName(sys.name) : t('overview.noSystem') }}
      </div>
    </div>

    <button
      v-if="hasParent"
      class="mb-3 flex w-full items-center gap-1.5 rounded-md border border-(--border-color) bg-(--card-bg) px-2 py-1.5 text-sm text-(--text-secondary) transition-colors hover:border-(--accent) hover:text-(--accent)"
      @click="goBack"
    >
      <ArrowLeft class="h-3.5 w-3.5" />
      {{ t('overview.backToParent') }}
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
        <div class="text-xs text-(--text-muted) capitalize">
          {{ t(`common.${label}`) }}
        </div>
      </div>
    </div>

    <section v-if="sys && sys.system_inputs.length > 0" class="mb-4">
      <div
        class="mb-1.5 flex items-center gap-1.5 text-xs font-semibold tracking-wide text-(--text-muted) uppercase"
      >
        <CircleDot class="h-3.5 w-3.5 text-(--success)" />
        {{ t('overview.exposedInputs') }}
      </div>
      <div class="space-y-1">
        <button
          v-for="inp in sys.system_inputs"
          :key="inp.name"
          class="flex w-full min-w-0 items-center gap-2 rounded-md border px-2 py-1.5 text-left text-sm transition-colors"
          :class="rowClass(`__in_${inp.name}`)"
          @click="selectNode(`__in_${inp.name}`)"
        >
          <span
            class="shrink-0 rounded bg-(--success)/10 px-1 py-px text-[10px] font-semibold text-(--success)"
            >IN</span
          >
          <span class="min-w-0 flex-1 truncate font-medium">{{ inp.name }}</span>
        </button>
      </div>
    </section>

    <section v-if="sys && sys.system_outputs.length > 0" class="mb-4">
      <div
        class="mb-1.5 flex items-center gap-1.5 text-xs font-semibold tracking-wide text-(--text-muted) uppercase"
      >
        <CircleDot class="h-3.5 w-3.5 text-(--accent)" />
        {{ t('overview.exposedOutputs') }}
      </div>
      <div class="space-y-1">
        <button
          v-for="out in sys.system_outputs"
          :key="out.name"
          class="flex w-full min-w-0 items-center gap-2 rounded-md border px-2 py-1.5 text-left text-sm transition-colors"
          :class="rowClass(`__out_${out.name}`)"
          @click="selectNode(`__out_${out.name}`)"
        >
          <span
            class="shrink-0 rounded bg-(--accent)/10 px-1 py-px text-[10px] font-semibold text-(--accent)"
            >OUT</span
          >
          <span class="min-w-0 flex-1 truncate font-medium">{{ out.name }}</span>
        </button>
      </div>
    </section>

    <section v-if="subsystemEntries.length > 0" class="mb-4">
      <div
        class="mb-1.5 flex items-center gap-1.5 text-xs font-semibold tracking-wide text-(--text-muted) uppercase"
      >
        <Layers class="h-3.5 w-3.5 text-(--node-subsystem)" />
        {{ t('common.subsystems') }}
      </div>
      <div class="space-y-1">
        <div
          v-for="entry in subsystemEntries"
          :key="entry.path"
          class="flex min-w-0 overflow-hidden rounded-md border transition-colors"
          :class="rowClass(entry.path)"
        >
          <button
            class="min-w-0 flex-1 px-2 py-1.5 text-left text-sm"
            @click="selectNode(entry.path)"
            @dblclick="enterSubsystem(entry.path)"
          >
            <span class="font-medium wrap-anywhere">{{ entry.name }}</span>
          </button>
          <button
            class="flex w-8 shrink-0 items-center justify-center border-l border-(--border-color)/70 hover:bg-(--card-bg-soft) focus-visible:outline-2 focus-visible:outline-(--accent)"
            :title="t('overview.enterSubsystem', { name: entry.name })"
            :aria-label="t('overview.enterSubsystem', { name: entry.name })"
            @click="enterSubsystem(entry.path)"
          >
            <ChevronRight class="h-3.5 w-3.5" />
          </button>
        </div>
      </div>
    </section>

    <section v-if="blockEntries.length > 0" class="mb-4">
      <div
        class="mb-1.5 flex items-center gap-1.5 text-xs font-semibold tracking-wide text-(--text-muted) uppercase"
      >
        <Box class="h-3.5 w-3.5 text-(--text-muted)" />
        {{ t('common.blocks') }}
      </div>
      <div class="space-y-1">
        <div
          v-for="block in blockEntries"
          :key="block.path"
          class="overflow-hidden rounded-md border transition-colors"
          :class="rowClass(block.path)"
        >
          <button
            class="flex w-full min-w-0 items-center gap-2 px-2 py-1.5 text-left text-sm"
            @click="selectNode(block.path)"
          >
            <Box class="h-3.5 w-3.5 shrink-0 text-(--accent)" />
            <span class="min-w-0 flex-1 truncate font-medium" :title="leafName(block.path)">{{
              leafName(block.path)
            }}</span>
            <span
              class="max-w-24 shrink truncate text-xs text-(--text-disabled)"
              :title="block.type_id"
              >{{ block.type_id }}</span
            >
          </button>

          <div v-if="hasVariables(block)" class="border-t border-(--border-color)/70 px-2 py-1.5">
            <div class="space-y-1">
              <div
                v-for="port in block.statesList"
                :key="port.path"
                class="flex min-w-0 items-center gap-1.5 text-[11px]"
              >
                <span
                  class="shrink-0 rounded px-1 py-px text-[10px] font-semibold"
                  :class="variableBadgeClass('state')"
                  >{{ variableBadge('state') }}</span
                >
                <span class="min-w-0 flex-1 truncate text-(--text-muted)">{{ port.name }}</span>
                <span class="shrink-0 font-mono text-[10px] text-(--text-disabled)">{{
                  dimText(port.dim)
                }}</span>
                <span
                  v-if="port.manifold"
                  class="shrink-0 font-mono text-[10px] text-(--warning)/75"
                  >{{ port.manifold
                  }}<template v-if="port.representation">
                    / {{ port.representation }}</template
                  ></span
                >
              </div>

              <div
                v-for="port in block.discreteStatesList"
                :key="port.path"
                class="flex min-w-0 items-center gap-1.5 text-[11px]"
              >
                <span
                  class="shrink-0 rounded px-1 py-px text-[10px] font-semibold"
                  :class="variableBadgeClass('discrete_state')"
                  >{{ variableBadge('discrete_state') }}</span
                >
                <span class="min-w-0 flex-1 truncate text-(--text-muted)">{{ port.name }}</span>
                <span class="shrink-0 font-mono text-[10px] text-(--text-disabled)">{{
                  dimText(port.dim)
                }}</span>
              </div>

              <div
                v-for="port in block.paramsList"
                :key="port.path"
                class="flex min-w-0 items-center gap-1.5 text-[11px]"
              >
                <span
                  class="shrink-0 rounded px-1 py-px text-[10px] font-semibold"
                  :class="variableBadgeClass('param')"
                  >{{ variableBadge('param') }}</span
                >
                <span class="min-w-0 flex-1 truncate text-(--text-muted)">{{ port.name }}</span>
                <span class="shrink-0 font-mono text-[10px] text-(--text-disabled)">{{
                  dimText(port.dim)
                }}</span>
                <span
                  v-if="port.default_value !== undefined"
                  class="min-w-0 shrink truncate font-mono text-[10px] text-(--text-muted)"
                  >={{ defaultPreview(port.default_value) }}</span
                >
              </div>
            </div>
          </div>
        </div>
      </div>
    </section>

    <section v-if="sys && sys.connections.length > 0">
      <div
        class="mb-1.5 flex items-center gap-1.5 text-xs font-semibold tracking-wide text-(--text-muted) uppercase"
      >
        <Route class="h-3.5 w-3.5" />
        {{ t('common.connections') }}
      </div>
      <div class="rounded-md border border-(--border-color) bg-(--card-bg) p-2">
        <div class="text-sm font-semibold text-(--text-primary)">
          {{ sys.connections.length }}
        </div>
        <div class="text-xs text-(--text-muted)">
          {{ t('overview.activeLinks') }}
        </div>
      </div>
    </section>
  </div>
</template>
