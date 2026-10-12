<script setup lang="ts">
// 本文件职责：左侧系统概览，列出当前层级的暴露端口、子系统、块、变量与两类连接，
// 各栏目可折叠，条目与画布选中/悬停双向联动。
import { computed } from 'vue'
import { ArrowLeft, Box, ChevronRight, CircleDot, Layers, Route } from 'lucide-vue-next'
import { useSystemStore } from '@/stores/systemStore'
import { useUiStore } from '@/stores/uiStore'
import { previewDefaultValue } from '@/utils/payload'
import { useI18n } from 'vue-i18n'
import type { BlockData, PortDecl } from '@/types'
import { leafName } from '@/utils/path'
import PanelSection from './PanelSection.vue'
import MarkdownDescription from '../base/MarkdownDescription.vue'

/** 概览列表使用的块视图：在块数据上附带路径与三类变量的明细列表。 */
type OverviewBlock = BlockData & {
  path: string
  statesList: PortDecl[]
  discreteStatesList: PortDecl[]
  paramsList: PortDecl[]
}

/** 概览面板支持的变量类别。 */
type VariableKind = 'state' | 'dstate' | 'param'

const { t } = useI18n()
const systemStore = useSystemStore()
const uiStore = useUiStore()

const sys = computed(() => systemStore.currentSystem)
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

const connectionEntries = computed(() => systemStore.connectionEntries)
const jacobianEntries = computed(() => systemStore.jacobianEntries)
const connectionCount = computed(
  () => connectionEntries.value.length + jacobianEntries.value.length,
)

function selectNode(name: string) {
  systemStore.selectNode(name)
}

function selectEdge(edgeId: string) {
  systemStore.selectEdge(edgeId)
}

function goBack() {
  systemStore.navigateToLevel(systemStore.pathStack.length - 1)
}

function enterSubsystem(path: string) {
  systemStore.enterSubsystem(path)
}

/**
 * 节点行的样式：主高亮（选中或悬停）用强调色，关联节点用柔强调色，其余为常态。
 *
 * @param id 节点 id。
 * @returns 供 `:class` 使用的类名字符串。
 */
function rowClass(id: string) {
  const { highlight } = systemStore
  if (highlight.primaryNode === id) {
    return 'border-(--accent) bg-(--accent-soft) text-(--accent)'
  }
  if (highlight.nodes.has(id)) {
    return 'border-(--accent-soft) bg-(--card-bg-soft) text-(--text-secondary)'
  }
  return 'border-transparent bg-(--card-bg) text-(--text-secondary) hover:border-(--border-color) hover:bg-(--card-bg-soft)'
}

/**
 * 连接行的样式，规则与节点行一致但使用边高亮集合。
 *
 * @param edgeId 画布边 id。
 * @returns 供 `:class` 使用的类名字符串。
 */
function edgeRowClass(edgeId: string) {
  const { highlight } = systemStore
  if (highlight.primaryEdge === edgeId) {
    return 'border-(--accent) bg-(--accent-soft) text-(--accent)'
  }
  if (highlight.edges.has(edgeId)) {
    return 'border-(--accent-soft) bg-(--card-bg-soft) text-(--text-secondary)'
  }
  return 'border-transparent bg-(--card-bg) text-(--text-secondary) hover:border-(--border-color) hover:bg-(--card-bg-soft)'
}

function variableBadge(kind: VariableKind) {
  if (kind === 'state') return 'X'
  if (kind === 'dstate') return 'XD'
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
  <div class="flex h-full min-h-0 flex-col overflow-y-auto p-2">
    <div class="mb-1 flex items-center justify-between gap-1">
      <div class="truncate text-[11px] font-semibold tracking-wide text-(--text-muted) uppercase">
        {{ t('common.system') }}
      </div>
      <div class="flex shrink-0 items-center gap-0.5">
        <button
          type="button"
          class="rounded px-1 py-px text-[10px] text-(--text-muted) transition-colors hover:bg-(--card-bg-soft) hover:text-(--accent)"
          @click="uiStore.expandAllSections()"
        >
          {{ t('overview.expandAll') }}
        </button>
        <button
          type="button"
          class="rounded px-1 py-px text-[10px] text-(--text-muted) transition-colors hover:bg-(--card-bg-soft) hover:text-(--accent)"
          @click="uiStore.collapseAllSections()"
        >
          {{ t('overview.collapseAll') }}
        </button>
      </div>
    </div>
    <div class="mb-2 truncate text-xs font-semibold text-(--text-primary)">
      {{ sys ? leafName(sys.name) : t('overview.noSystem') }}
    </div>

    <MarkdownDescription
      v-if="sys?.description"
      :key="systemStore.currentSystemPath"
      class="mb-2 text-[11px] leading-4 text-(--text-secondary)"
      :source="sys.description"
    />

    <button
      v-if="hasParent"
      class="mb-2 flex w-full items-center gap-1 rounded border border-(--border-color) bg-(--card-bg) px-1.5 py-1 text-[11px] text-(--text-secondary) transition-colors hover:border-(--accent) hover:text-(--accent)"
      @click="goBack"
    >
      <ArrowLeft class="h-3 w-3" />
      {{ t('overview.backToParent') }}
    </button>

    <div v-if="stats" class="mb-3 grid grid-cols-3 gap-1">
      <div
        v-for="[label, value] in Object.entries(stats)"
        :key="label"
        class="rounded border border-(--border-color) bg-(--card-bg) px-1.5 py-1"
      >
        <div class="text-sm font-semibold text-(--text-primary)">
          {{ value }}
        </div>
        <div class="truncate text-[10px] text-(--text-muted) capitalize">
          {{ t(`common.${label}`) }}
        </div>
      </div>
    </div>

    <PanelSection
      v-if="sys && sys.system_inputs.length > 0"
      section-id="exposedInputs"
      :title="t('overview.exposedInputs')"
      :count="sys.system_inputs.length"
    >
      <template #icon>
        <CircleDot class="h-3 w-3 shrink-0 text-(--success)" />
      </template>
      <button
        v-for="inp in sys.system_inputs"
        :key="inp.name"
        class="flex w-full min-w-0 items-center gap-1.5 rounded border px-1.5 py-1 text-left text-[11px] transition-colors"
        :class="rowClass(`__in_${inp.name}`)"
        @click="selectNode(`__in_${inp.name}`)"
        @mouseenter="systemStore.hoverNode(`__in_${inp.name}`)"
        @mouseleave="systemStore.clearHover()"
      >
        <span
          class="shrink-0 rounded bg-(--success)/10 px-1 py-px text-[9px] font-semibold text-(--success)"
          >IN</span
        >
        <span class="min-w-0 flex-1 truncate font-medium" :title="inp.name">{{ inp.name }}</span>
      </button>
    </PanelSection>

    <PanelSection
      v-if="sys && sys.system_outputs.length > 0"
      section-id="exposedOutputs"
      :title="t('overview.exposedOutputs')"
      :count="sys.system_outputs.length"
    >
      <template #icon>
        <CircleDot class="h-3 w-3 shrink-0 text-(--accent)" />
      </template>
      <button
        v-for="out in sys.system_outputs"
        :key="out.name"
        class="flex w-full min-w-0 items-center gap-1.5 rounded border px-1.5 py-1 text-left text-[11px] transition-colors"
        :class="rowClass(`__out_${out.name}`)"
        @click="selectNode(`__out_${out.name}`)"
        @mouseenter="systemStore.hoverNode(`__out_${out.name}`)"
        @mouseleave="systemStore.clearHover()"
      >
        <span
          class="shrink-0 rounded bg-(--accent)/10 px-1 py-px text-[9px] font-semibold text-(--accent)"
          >OUT</span
        >
        <span class="min-w-0 flex-1 truncate font-medium" :title="out.name">{{ out.name }}</span>
      </button>
    </PanelSection>

    <PanelSection
      v-if="subsystemEntries.length > 0"
      section-id="subsystems"
      :title="t('common.subsystems')"
      :count="subsystemEntries.length"
    >
      <template #icon>
        <Layers class="h-3 w-3 shrink-0 text-(--node-subsystem)" />
      </template>
      <div
        v-for="entry in subsystemEntries"
        :key="entry.path"
        class="flex min-w-0 overflow-hidden rounded border transition-colors"
        :class="rowClass(entry.path)"
        @mouseenter="systemStore.hoverNode(entry.path)"
        @mouseleave="systemStore.clearHover()"
      >
        <button
          class="min-w-0 flex-1 px-1.5 py-1 text-left text-[11px]"
          @click="selectNode(entry.path)"
          @dblclick="enterSubsystem(entry.path)"
        >
          <span class="font-medium wrap-anywhere">{{ entry.name }}</span>
        </button>
        <button
          class="flex w-6 shrink-0 items-center justify-center border-l border-(--border-color)/70 hover:bg-(--card-bg-soft) focus-visible:outline-2 focus-visible:outline-(--accent)"
          :title="t('overview.enterSubsystem', { name: entry.name })"
          :aria-label="t('overview.enterSubsystem', { name: entry.name })"
          @click="enterSubsystem(entry.path)"
        >
          <ChevronRight class="h-3 w-3" />
        </button>
      </div>
    </PanelSection>

    <PanelSection
      v-if="blockEntries.length > 0"
      section-id="blocks"
      :title="t('common.blocks')"
      :count="blockEntries.length"
    >
      <template #icon>
        <Box class="h-3 w-3 shrink-0 text-(--text-muted)" />
      </template>
      <div
        v-for="block in blockEntries"
        :key="block.path"
        class="overflow-hidden rounded border transition-colors"
        :class="rowClass(block.path)"
        @mouseenter="systemStore.hoverNode(block.path)"
        @mouseleave="systemStore.clearHover()"
      >
        <button
          class="flex w-full min-w-0 items-center gap-1.5 px-1.5 py-1 text-left text-[11px]"
          @click="selectNode(block.path)"
        >
          <Box class="h-3 w-3 shrink-0 text-(--accent)" />
          <span class="min-w-0 flex-1 truncate font-medium" :title="leafName(block.path)">{{
            leafName(block.path)
          }}</span>
          <span
            class="max-w-24 shrink truncate text-[10px] text-(--text-disabled)"
            :title="block.type_id"
            >{{ block.type_id }}</span
          >
        </button>

        <div v-if="hasVariables(block)" class="border-t border-(--border-color)/70 px-1.5 py-1">
          <div class="space-y-0.5">
            <div
              v-for="port in block.statesList"
              :key="port.path"
              class="flex min-w-0 items-center gap-1 text-[10px]"
            >
              <span
                class="shrink-0 rounded px-1 py-px text-[9px] font-semibold"
                :class="variableBadgeClass('state')"
                >{{ variableBadge('state') }}</span
              >
              <span class="min-w-0 flex-1 truncate text-(--text-muted)">{{ port.name }}</span>
              <span class="shrink-0 font-mono text-[9px] text-(--text-disabled)">{{
                dimText(port.dim)
              }}</span>
              <span v-if="port.manifold" class="shrink-0 font-mono text-[9px] text-(--warning)/75"
                >{{ port.manifold
                }}<template v-if="port.representation"> / {{ port.representation }}</template></span
              >
            </div>

            <div
              v-for="port in block.discreteStatesList"
              :key="port.path"
              class="flex min-w-0 items-center gap-1 text-[10px]"
            >
              <span
                class="shrink-0 rounded px-1 py-px text-[9px] font-semibold"
                :class="variableBadgeClass('dstate')"
                >{{ variableBadge('dstate') }}</span
              >
              <span class="min-w-0 flex-1 truncate text-(--text-muted)">{{ port.name }}</span>
              <span class="shrink-0 font-mono text-[9px] text-(--text-disabled)">{{
                dimText(port.dim)
              }}</span>
            </div>

            <div
              v-for="port in block.paramsList"
              :key="port.path"
              class="flex min-w-0 items-center gap-1 text-[10px]"
            >
              <span
                class="shrink-0 rounded px-1 py-px text-[9px] font-semibold"
                :class="variableBadgeClass('param')"
                >{{ variableBadge('param') }}</span
              >
              <span class="min-w-0 flex-1 truncate text-(--text-muted)">{{ port.name }}</span>
              <span class="shrink-0 font-mono text-[9px] text-(--text-disabled)">{{
                dimText(port.dim)
              }}</span>
              <span
                v-if="port.default_value !== undefined"
                class="min-w-0 shrink truncate font-mono text-[9px] text-(--text-muted)"
                >={{ defaultPreview(port.default_value) }}</span
              >
            </div>
          </div>
        </div>
      </div>
    </PanelSection>

    <PanelSection
      v-if="sys && connectionCount > 0"
      section-id="connections"
      :title="t('common.connections')"
      :count="connectionCount"
    >
      <template #icon>
        <Route class="h-3 w-3 shrink-0 text-(--node-expression)" />
      </template>

      <div v-if="connectionEntries.length > 0">
        <div class="px-1 pb-0.5 text-[10px] text-(--text-disabled)">
          {{ t('overview.groupToOutput') }}
        </div>
        <button
          v-for="entry in connectionEntries"
          :key="entry.edgeId"
          class="flex w-full min-w-0 items-center gap-1 rounded border px-1.5 py-1 text-left text-[10px] transition-colors"
          :class="edgeRowClass(entry.edgeId)"
          :title="`${entry.srcLabel} → ${entry.dstLabel}`"
          @click="selectEdge(entry.edgeId)"
          @mouseenter="systemStore.hoverEdge(entry.edgeId)"
          @mouseleave="systemStore.clearHover()"
        >
          <span
            class="shrink-0 rounded bg-(--accent)/10 px-1 py-px text-[9px] font-semibold text-(--accent)"
            >I/O</span
          >
          <span class="min-w-0 flex-1 truncate font-mono">
            {{ entry.srcLabel }}
            <span class="text-(--text-disabled)">→</span>
            {{ entry.dstLabel }}
          </span>
        </button>
      </div>

      <div v-if="jacobianEntries.length > 0" class="pt-0.5">
        <div class="px-1 pb-0.5 text-[10px] text-(--text-disabled)">
          {{ t('overview.jacobianDependencies') }}
        </div>
        <button
          v-for="entry in jacobianEntries"
          :key="entry.edgeId"
          class="flex w-full min-w-0 items-center gap-1 rounded border px-1.5 py-1 text-left text-[10px] transition-colors"
          :class="edgeRowClass(entry.edgeId)"
          :title="`${entry.srcLabel} → ${entry.dstLabel}`"
          @click="selectEdge(entry.edgeId)"
          @mouseenter="systemStore.hoverEdge(entry.edgeId)"
          @mouseleave="systemStore.clearHover()"
        >
          <span
            class="shrink-0 rounded bg-(--node-jacobian)/10 px-1 py-px text-[9px] font-semibold text-(--node-jacobian)"
            >JAC</span
          >
          <span class="min-w-0 flex-1 truncate font-mono">
            {{ entry.srcLabel }}
            <span class="text-(--text-disabled)">→</span>
            {{ entry.dstLabel }}
          </span>
          <span class="max-w-20 shrink-0 truncate text-[9px] text-(--text-disabled)">{{
            entry.name
          }}</span>
        </button>
      </div>
    </PanelSection>
  </div>
</template>
