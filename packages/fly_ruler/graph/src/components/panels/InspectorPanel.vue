<script setup lang="ts">
// 本文件职责：右侧检视面板，按选中项类别展示块/子系统/端口/连接/求导依赖的详细信息。
import { computed } from 'vue'
import {
  ArrowDown,
  ArrowRightLeft,
  Box,
  CircleDot,
  Hash,
  Info,
  Layers,
  Route,
  Sigma,
  Tag,
} from 'lucide-vue-next'
import { useSystemStore } from '@/stores/systemStore'
import { formatIrValue, isComplexIrValue } from '@/utils/payload'
import { useI18n } from 'vue-i18n'
import type { BlockData, JacobianRequest, PortData, PortKind } from '@/types'
import { leafName, relativePortRef } from '@/utils/path'
import { indexEffects } from '@/utils/effectCatalog'
import EffectCatalogSection from './EffectCatalogSection.vue'
import PortCard from '../base/PortCard.vue'

import MarkdownDescription from '../base/MarkdownDescription.vue'

const { t } = useI18n()
const systemStore = useSystemStore()

const block = computed(() => systemStore.selectedBlock)
const subsystem = computed(() => systemStore.selectedSubsystem)
const exposedInput = computed(() => systemStore.selectedExposedInput)
const exposedOutput = computed(() => systemStore.selectedExposedOutput)
const selectedConnection = computed(() => systemStore.selectedConnection)
const selectedJacobian = computed(() => systemStore.selectedJacobian)
const selectedJacobianRequest = computed(() => systemStore.selectedJacobianRequest)
const selectedKind = computed(() => systemStore.selectedKind)
const selectedPath = computed(() => systemStore.selectedPath)

const effectIndex = computed(() => (systemStore.system ? indexEffects(systemStore.system) : null))
const effectRows = computed(() => {
  const index = effectIndex.value
  if (!index) return []
  const path = selectedPath.value
  if (block.value && path) {
    if (block.value.type_id === 'Effect') {
      const publicPaths = index.blockEffects.get(path)
      return index.rows.filter((row) => publicPaths?.has(row.path))
    }
    return index.rows.filter((row) => row.owner === path)
  }
  const scope = subsystem.value ?? systemStore.currentSystem
  const owner = scope && index.scopes.get(scope)
  return owner
    ? index.rows.filter((row) => row.owner === owner || row.owner.startsWith(`${owner}.`))
    : []
})

function declToPort(spec: {
  name: string
  kind: string
  dim: number[]
  dtype: string
  description: string
  unit: string
  manifold?: string
  representation?: 'Quaternion' | 'RotationMatrix'
  default_value?: unknown
}): PortData {
  return {
    name: spec.name,
    kind: spec.kind as PortKind,
    dtype: spec.dtype,
    dim: spec.dim,
    description: spec.description,
    unit: spec.unit,
    manifold: spec.manifold,
    representation: spec.representation,
    default_value: spec.default_value,
  }
}

function collectBlockPorts(def: BlockData): PortData[] {
  if (!def) return []
  return [
    ...Object.values(def.inputs ?? {}).map((p) => declToPort(p)),
    ...Object.values(def.outputs ?? {}).map((p) => declToPort(p)),
    ...Object.values(def.states ?? {}).map((p) => declToPort(p)),
    ...Object.values(def.discrete_states ?? {}).map((p) => declToPort(p)),
    ...Object.values(def.params ?? {}).map((p) => declToPort(p)),
  ]
}

type GroupKind = 'inputs' | 'outputs' | 'states' | 'discreteStates' | 'params'

const portGroups = computed(() => {
  const ports = collectBlockPorts(block.value!)
  return [
    {
      kind: 'inputs' as GroupKind,
      tone: 'success',
      ports: ports.filter((p) => p.kind === 'input'),
    },
    {
      kind: 'outputs' as GroupKind,
      tone: 'accent',
      ports: ports.filter((p) => p.kind === 'output'),
    },
    {
      kind: 'states' as GroupKind,
      tone: 'warning',
      ports: ports.filter((p) => p.kind === 'state'),
    },
    {
      kind: 'discreteStates' as GroupKind,
      tone: 'warning',
      ports: ports.filter((p) => p.kind === 'dstate'),
    },
    {
      kind: 'params' as GroupKind,
      tone: 'muted',
      ports: ports.filter((p) => p.kind === 'param'),
    },
  ]
})

function groupLabel(kind: GroupKind): string {
  const map: Record<GroupKind, string> = {
    inputs: 'inspector.inputsHeader',
    outputs: 'inspector.outputsHeader',
    states: 'inspector.statesXHeader',
    discreteStates: 'inspector.discreteStatesXDHeader',
    params: 'inspector.paramsHeader',
  }
  return t(map[kind])
}

const inputs = computed(() => portGroups.value[0].ports)
const outputs = computed(() => portGroups.value[1].ports)
const states = computed(() => portGroups.value[2].ports)
const discreteStates = computed(() => portGroups.value[3].ports)
const params = computed(() => portGroups.value[4].ports)
const configEntries = computed(() => Object.entries(block.value?.config ?? {}))

const exposedInputPorts = computed<PortData[]>(() =>
  (subsystem.value?.system_inputs ?? []).map((p) => ({
    name: p.name,
    kind: 'input' as PortKind,
    dtype: p.dtype,
    dim: p.dim,
    description: p.description,
    unit: p.unit,
    default_value: p.default_value,
  })),
)
const exposedOutputPorts = computed<PortData[]>(() =>
  (subsystem.value?.system_outputs ?? []).map((p) => ({
    name: p.name,
    kind: 'output' as PortKind,
    dtype: p.dtype,
    dim: p.dim,
    description: p.description,
    unit: p.unit,
    default_value: p.default_value,
  })),
)

const selectedExposed = computed(() => exposedInput.value ?? exposedOutput.value)
const subsystemBlocks = computed(() =>
  Object.entries(subsystem.value?.blocks ?? {}).map(([path, definition]) => ({
    path,
    name: leafName(path),
    typeId: definition.type_id,
  })),
)
const subsystemConnections = computed(() => {
  const basePath = selectedPath.value ?? systemStore.currentSystemPath
  return (subsystem.value?.connections ?? []).map((connection) => ({
    ...connection,
    srcLabel: relativePortRef(connection.src, basePath),
    dstLabel: relativePortRef(connection.dst, basePath),
  }))
})

/** 连接或求导依赖的端点描述行，源在前、目标在后。 */
const endpointRows = computed(() => {
  const entry = selectedConnection.value ?? selectedJacobian.value
  if (!entry) return []
  return [
    {
      key: 'source',
      label: t('inspector.source'),
      text: entry.srcLabel,
      ref: entry.src,
      port: entry.sourcePort,
    },
    {
      key: 'target',
      label: t('inspector.target'),
      text: entry.dstLabel,
      ref: entry.dst,
      port: entry.targetPort,
    },
  ]
})

/**
 * 端点卡片：端点本身就是端口，因此复用块/子系统用的端口卡片，并把解析到的端口
 * 声明一并带过去；解析不到时只渲染端口名与引用。
 */
const endpointCards = computed(() =>
  endpointRows.value.map((row) => ({
    ...row,
    portData:
      row.key === 'source'
        ? systemStore.endpointPortData.source
        : systemStore.endpointPortData.target,
  })),
)

/** 连接的固定属性行。 */
const connectionAttributes = computed(() => {
  const entry = selectedConnection.value
  if (!entry) return []
  return [
    { key: 'edgeId', label: t('inspector.edgeId'), value: entry.edgeId },
    { key: 'sourcePort', label: t('inspector.sourcePort'), value: entry.sourcePort },
    { key: 'targetPort', label: t('inspector.targetPort'), value: entry.targetPort },
    {
      key: 'srcExposed',
      label: t('inspector.exposedInputFlag'),
      value: entry.srcExposed ? t('common.yes') : t('common.no'),
    },
    {
      key: 'dstExposed',
      label: t('inspector.exposedOutputFlag'),
      value: entry.dstExposed ? t('common.yes') : t('common.no'),
    },
  ]
})

/**
 * 把求导请求展开成可展示的键值行，空值行被丢弃。
 *
 * @param request 该块的求导请求描述。
 * @returns 依 IR 字段顺序排列的行。
 */
function jacobianFieldRows(request: JacobianRequest): { key: string; value: string }[] {
  const raw: [string, unknown][] = [
    ['name', request.name],
    ['scope_path', request.scope_path],
    ['block_path', request.block_path],
    ['result_path', request.result_path],
    ['output_path', request.output_path],
    ['wrt_path', request.wrt_path],
    ['output_dim', request.output_dim],
    ['wrt_dim', request.wrt_dim],
    ['output_manifold', request.output_manifold],
    ['wrt_manifold', request.wrt_manifold],
    ['output_representation', request.output_representation],
    ['wrt_representation', request.wrt_representation],
  ]
  return raw
    .filter(([, value]) => value !== undefined && value !== null && value !== '')
    .map(([key, value]) => ({
      key,
      value: Array.isArray(value) ? `[${value.join(',')}]` : String(value),
    }))
}

const jacobianRows = computed(() =>
  selectedJacobianRequest.value ? jacobianFieldRows(selectedJacobianRequest.value) : [],
)

function toneClass(tone: string) {
  if (tone === 'success') return 'bg-(--success)/10 text-(--success)'
  if (tone === 'accent') return 'bg-(--accent)/10 text-(--accent)'
  if (tone === 'warning') return 'bg-(--warning)/10 text-(--warning)'
  return 'bg-(--text-disabled)/10 text-(--text-muted)'
}
</script>

<template>
  <div class="flex h-full min-h-0 flex-col overflow-y-auto">
    <template v-if="selectedConnection">
      <div class="border-b border-(--border-color) bg-(--card-bg-soft) px-2.5 py-2">
        <div class="flex items-start gap-2">
          <Route class="mt-0.5 h-3.5 w-3.5 text-(--accent)" />
          <div class="min-w-0">
            <div class="text-[11px] font-semibold wrap-anywhere text-(--text-primary)">
              {{ selectedConnection.srcLabel }} → {{ selectedConnection.dstLabel }}
            </div>
            <div class="mt-1 flex flex-wrap items-center gap-1">
              <span
                class="rounded bg-(--accent)/10 px-1 py-px text-[9px] font-semibold text-(--accent)"
                >{{ t('overview.groupToOutput') }}</span
              >
              <span class="font-mono text-[10px] text-(--text-disabled)">{{
                selectedConnection.edgeId
              }}</span>
            </div>
          </div>
        </div>
      </div>

      <section class="space-y-1 border-b border-(--border-color) px-2.5 py-2">
        <div
          class="mb-1 flex items-center gap-1.5 text-[11px] font-semibold tracking-wide text-(--text-muted) uppercase"
        >
          <ArrowRightLeft class="h-3 w-3 text-(--accent)" />
          {{ t('inspector.endpoints') }}
        </div>
        <PortCard
          v-for="row in endpointCards"
          :key="`${row.key}:${row.text}`"
          :label="row.label"
          :name="row.port"
          :port-ref="row.text"
          :port="row.portData"
        />
      </section>

      <section class="space-y-1 px-2.5 py-2">
        <div
          class="mb-1 flex items-center gap-1.5 text-[11px] font-semibold tracking-wide text-(--text-muted) uppercase"
        >
          <Info class="h-3 w-3" />
          {{ t('inspector.attributes') }}
        </div>
        <div
          v-for="row in connectionAttributes"
          :key="row.key"
          class="flex min-w-0 items-center gap-2 rounded border border-(--border-color) bg-(--card-bg) px-2 py-1"
        >
          <span class="shrink-0 text-[10px] text-(--text-muted)">{{ row.label }}</span>
          <span class="ml-auto min-w-0 truncate font-mono text-[10px] text-(--text-secondary)">{{
            row.value
          }}</span>
        </div>
      </section>
    </template>

    <template v-else-if="selectedJacobian">
      <div class="border-b border-(--border-color) bg-(--card-bg-soft) px-2.5 py-2">
        <div class="flex items-start gap-2">
          <Sigma class="mt-0.5 h-3.5 w-3.5 text-(--node-jacobian)" />
          <div class="min-w-0">
            <div class="text-[11px] font-semibold wrap-anywhere text-(--text-primary)">
              {{ selectedJacobian.name }}
            </div>
            <div class="mt-1 flex flex-wrap items-center gap-1">
              <span
                class="rounded bg-(--node-jacobian)/10 px-1 py-px text-[9px] font-semibold text-(--node-jacobian)"
                >JAC</span
              >
              <span class="text-[10px] text-(--text-muted)">
                {{
                  selectedJacobian.role === 'output'
                    ? t('inspector.jacobianRoleOutput')
                    : t('inspector.jacobianRoleWrt')
                }}
              </span>
              <span class="font-mono text-[10px] text-(--text-disabled)">{{
                selectedJacobian.blockPath
              }}</span>
            </div>
          </div>
        </div>
      </div>

      <section class="space-y-1 border-b border-(--border-color) px-2.5 py-2">
        <div
          class="mb-1 flex items-center gap-1.5 text-[11px] font-semibold tracking-wide text-(--text-muted) uppercase"
        >
          <ArrowRightLeft class="h-3 w-3 text-(--node-jacobian)" />
          {{ t('inspector.jacobianDependency') }}
        </div>
        <PortCard
          v-for="row in endpointCards"
          :key="`${row.key}:${row.text}`"
          :label="row.label"
          :name="row.port"
          :port-ref="row.text"
          :port="row.portData"
        />
      </section>

      <section v-if="jacobianRows.length > 0" class="space-y-1 px-2.5 py-2">
        <div
          class="mb-1 flex items-center gap-1.5 text-[11px] font-semibold tracking-wide text-(--text-muted) uppercase"
        >
          <Hash class="h-3 w-3 text-(--text-disabled)" />
          {{ t('inspector.jacobianRequest') }}
        </div>
        <div
          v-for="row in jacobianRows"
          :key="row.key"
          class="flex min-w-0 items-baseline gap-2 rounded border border-(--border-color) bg-(--card-bg) px-2 py-1"
        >
          <span class="shrink-0 font-mono text-[10px] text-(--text-muted)">{{ row.key }}</span>
          <span
            class="ml-auto min-w-0 text-right font-mono text-[10px] wrap-anywhere text-(--text-secondary)"
            >{{ row.value }}</span
          >
        </div>
      </section>
    </template>

    <template v-else-if="block">
      <div class="border-b border-(--border-color) bg-(--card-bg-soft) px-2.5 py-2">
        <div class="flex items-start gap-2">
          <Box class="mt-0.5 h-3.5 w-3.5 text-(--accent)" />
          <div class="min-w-0">
            <div class="text-[11px] font-semibold wrap-anywhere text-(--text-primary)">
              {{ leafName(systemStore.selectedNodeId ?? '') }}
            </div>
            <div class="mt-1 flex flex-wrap items-center gap-1.5">
              <span
                class="inline-block max-w-full truncate rounded bg-(--accent-soft) px-1 py-px text-[10px] font-medium text-(--accent)"
                :title="block.type_id"
                >{{ block.type_id }}</span
              >
              <span class="text-[10px] text-(--text-muted)">
                {{
                  t('inspector.portSummary', {
                    i: inputs.length,
                    o: outputs.length,
                    x: states.length,
                    d: discreteStates.length,
                    p: params.length,
                  })
                }}
              </span>
            </div>
            <div v-if="selectedPath" class="mt-1 min-w-0">
              <div class="text-[10px] font-semibold tracking-wide text-(--text-disabled) uppercase">
                {{ t('inspector.path') }}
              </div>
              <div class="mt-0.5 font-mono text-[10px] leading-4 wrap-anywhere text-(--text-muted)">
                {{ selectedPath }}
              </div>
            </div>
            <MarkdownDescription
              v-if="block.description"
              :key="selectedPath ?? undefined"
              class="mt-2 text-[11px] leading-4 text-(--text-secondary)"
              :source="block.description"
            />
          </div>
        </div>
      </div>

      <EffectCatalogSection :rows="effectRows" />

      <section v-if="configEntries.length > 0" class="border-b border-(--border-color) px-2.5 py-2">
        <div
          class="mb-1 flex items-center gap-1.5 text-[11px] font-semibold tracking-wide text-(--text-muted) uppercase"
        >
          <Info class="h-3 w-3" />
          {{ t('inspector.config') }}
        </div>
        <div class="space-y-1">
          <div
            v-for="[key, val] in configEntries"
            :key="key"
            class="rounded border border-(--border-color) bg-(--card-bg) px-2 py-1"
          >
            <div class="mb-0.5 text-[11px] font-medium wrap-anywhere text-(--text-secondary)">
              {{ key }}
            </div>
            <pre
              v-if="isComplexIrValue(val)"
              class="max-h-36 overflow-y-auto rounded bg-(--card-bg-soft) p-1.5 font-mono text-[10px] wrap-anywhere whitespace-pre-wrap text-(--text-secondary)"
              >{{ formatIrValue(val) }}</pre
            >
            <code
              v-else
              class="font-mono text-[10px] wrap-anywhere whitespace-pre-wrap text-(--text-muted)"
              >{{ formatIrValue(val) }}</code
            >
          </div>
        </div>
      </section>

      <section v-if="jacobianRows.length > 0" class="border-b border-(--border-color) px-2.5 py-2">
        <div
          class="mb-1 flex items-center gap-1.5 text-[11px] font-semibold tracking-wide text-(--text-muted) uppercase"
        >
          <Sigma class="h-3 w-3 text-(--node-jacobian)" />
          {{ t('inspector.jacobianRequest') }}
        </div>
        <div
          v-for="row in jacobianRows"
          :key="row.key"
          class="flex min-w-0 items-baseline gap-2 rounded border border-(--border-color) bg-(--card-bg) px-2 py-1"
        >
          <span class="shrink-0 font-mono text-[10px] text-(--text-muted)">{{ row.key }}</span>
          <span
            class="ml-auto min-w-0 text-right font-mono text-[10px] wrap-anywhere text-(--text-secondary)"
            >{{ row.value }}</span
          >
        </div>
      </section>

      <section
        v-for="group in portGroups"
        v-show="group.ports.length > 0"
        :key="`${selectedPath}:${group.kind}`"
        class="border-b border-(--border-color) px-2.5 py-2 last:border-b-0"
      >
        <div
          class="mb-1 flex items-center gap-1.5 text-[11px] font-semibold tracking-wide text-(--text-muted) uppercase"
        >
          <ArrowRightLeft
            v-if="group.kind === 'inputs' || group.kind === 'outputs'"
            class="h-3 w-3"
            :class="group.kind === 'inputs' ? 'text-(--success)' : 'text-(--accent)'"
          />
          <Sigma
            v-else-if="group.kind === 'states' || group.kind === 'discreteStates'"
            class="h-3 w-3 text-(--warning)"
          />
          <Hash v-else class="h-3 w-3 text-(--text-disabled)" />
          {{ groupLabel(group.kind) }} ({{ group.ports.length }})
        </div>
        <div class="space-y-1">
          <PortCard
            v-for="port in group.ports"
            :key="`${selectedPath}:${port.name}`"
            :name="port.name"
            :port="port"
          />
        </div>
      </section>
    </template>

    <template v-else-if="subsystem">
      <div class="border-b border-(--border-color) bg-(--card-bg-soft) px-2.5 py-2">
        <div class="flex items-start gap-2">
          <Layers class="mt-0.5 h-3.5 w-3.5 text-(--warning)" />
          <div class="min-w-0">
            <div class="text-[11px] font-semibold wrap-anywhere text-(--text-primary)">
              {{ leafName(subsystem.name) }}
            </div>
            <div v-if="selectedPath" class="mt-1 min-w-0">
              <div class="text-[10px] font-semibold tracking-wide text-(--text-disabled) uppercase">
                {{ t('inspector.path') }}
              </div>
              <div class="mt-0.5 font-mono text-[10px] leading-4 wrap-anywhere text-(--text-muted)">
                {{ selectedPath }}
              </div>
            </div>
            <MarkdownDescription
              v-if="subsystem.description"
              :key="selectedPath ?? undefined"
              class="mt-2 text-[11px] leading-4 text-(--text-secondary)"
              :source="subsystem.description"
            />
            <div class="mt-1 text-[10px] text-(--text-muted)">
              {{
                t('inspector.blocksCount', {
                  b: Object.keys(subsystem.blocks).length,
                })
              }}
            </div>
          </div>
        </div>
      </div>

      <EffectCatalogSection :rows="effectRows" />

      <section class="border-b border-(--border-color) px-2.5 py-2">
        <div class="grid grid-cols-2 gap-1">
          <div class="rounded border border-(--border-color) bg-(--card-bg) px-2 py-1">
            <div class="text-sm font-semibold text-(--text-primary)">
              {{ subsystem.connections.length }}
            </div>
            <div class="text-[10px] text-(--text-muted)">
              {{ t('common.connections') }}
            </div>
          </div>
          <div class="rounded border border-(--border-color) bg-(--card-bg) px-2 py-1">
            <div class="text-sm font-semibold text-(--text-primary)">
              {{ subsystem.system_inputs.length + subsystem.system_outputs.length }}
            </div>
            <div class="text-[10px] text-(--text-muted)">
              {{ t('inspector.exposedPorts') }}
            </div>
          </div>
        </div>
      </section>

      <section class="border-b border-(--border-color) px-2.5 py-2">
        <div
          class="mb-1 flex items-center gap-1.5 text-[11px] font-semibold tracking-wide text-(--text-muted) uppercase"
        >
          <CircleDot class="h-3 w-3 text-(--success)" />
          {{ t('overview.exposedInputs') }} ({{ exposedInputPorts.length }})
        </div>
        <div v-if="exposedInputPorts.length > 0" class="space-y-1">
          <PortCard
            v-for="port in exposedInputPorts"
            :key="`${selectedPath}:${port.name}`"
            :name="port.name"
            :port="port"
            :fallback-description="t('inspector.noDescription')"
          />
        </div>
        <div v-else class="rounded bg-(--warning)/10 px-2 py-1 text-[10px] text-(--warning)">
          {{ t('inspector.noExposedInputs') }}
        </div>
      </section>

      <section class="border-b border-(--border-color) px-2.5 py-2">
        <div
          class="mb-1 flex items-center gap-1.5 text-[11px] font-semibold tracking-wide text-(--text-muted) uppercase"
        >
          <CircleDot class="h-3 w-3 text-(--accent)" />
          {{ t('overview.exposedOutputs') }} ({{ exposedOutputPorts.length }})
        </div>
        <div v-if="exposedOutputPorts.length > 0" class="space-y-1">
          <PortCard
            v-for="port in exposedOutputPorts"
            :key="`${selectedPath}:${port.name}`"
            :name="port.name"
            :port="port"
            :fallback-description="t('inspector.noDescription')"
          />
        </div>
        <div v-else class="rounded bg-(--warning)/10 px-2 py-1 text-[10px] text-(--warning)">
          {{ t('inspector.noExposedOutputs') }}
        </div>
      </section>

      <section
        v-if="subsystemBlocks.length > 0"
        class="border-b border-(--border-color) px-2.5 py-2"
      >
        <div
          class="mb-1 flex items-center gap-1.5 text-[11px] font-semibold tracking-wide text-(--text-muted) uppercase"
        >
          <Tag class="h-3 w-3 text-(--node-expression)" />
          {{ t('inspector.blocks') }} ({{ subsystemBlocks.length }})
        </div>
        <div class="space-y-1">
          <div
            v-for="comp in subsystemBlocks"
            :key="comp.path"
            class="rounded border border-(--border-color) bg-(--card-bg) px-2 py-1"
          >
            <div class="text-[11px] font-medium wrap-anywhere text-(--text-primary)">
              {{ comp.name }}
            </div>
            <div
              class="mt-0.5 flex items-center gap-1 font-mono text-[10px] text-(--text-disabled)"
            >
              <span class="wrap-anywhere">{{ comp.typeId }}</span>
            </div>
          </div>
        </div>
      </section>

      <section v-if="subsystemConnections.length > 0" class="px-2.5 py-2">
        <div
          class="mb-1 flex items-center gap-1.5 text-[11px] font-semibold tracking-wide text-(--text-muted) uppercase"
        >
          <Route class="h-3 w-3" />
          {{ t('common.connections') }}
        </div>
        <div class="space-y-0.5">
          <div
            v-for="conn in subsystemConnections"
            :key="`${conn.src}→${conn.dst}`"
            class="rounded bg-(--card-bg) px-2 py-1 font-mono text-[10px] leading-4 text-(--text-muted)"
          >
            <div class="wrap-anywhere">{{ conn.srcLabel }}</div>
            <ArrowDown class="my-0.5 h-3 w-3 text-(--text-disabled)" aria-hidden="true" />
            <div class="wrap-anywhere">{{ conn.dstLabel }}</div>
          </div>
        </div>
      </section>
    </template>

    <template v-else-if="selectedExposed">
      <div class="border-b border-(--border-color) bg-(--card-bg-soft) px-2.5 py-2">
        <div class="flex items-start gap-2">
          <CircleDot
            class="mt-0.5 h-3.5 w-3.5"
            :class="selectedKind === 'exposedInput' ? 'text-(--success)' : 'text-(--accent)'"
          />
          <div class="min-w-0">
            <div class="text-[11px] font-semibold wrap-anywhere text-(--text-primary)">
              {{ selectedExposed.name }}
            </div>
            <div v-if="selectedPath" class="mt-1 min-w-0">
              <div class="text-[10px] font-semibold tracking-wide text-(--text-disabled) uppercase">
                {{ t('inspector.path') }}
              </div>
              <div class="mt-0.5 font-mono text-[10px] leading-4 wrap-anywhere text-(--text-muted)">
                {{ selectedPath }}
              </div>
            </div>
            <div class="mt-1">
              <span
                class="rounded px-1 py-px text-[10px] font-semibold uppercase"
                :class="
                  selectedKind === 'exposedInput' ? toneClass('success') : toneClass('accent')
                "
                >{{
                  selectedKind === 'exposedInput'
                    ? t('inspector.exposedInput')
                    : t('inspector.exposedOutput')
                }}</span
              >
            </div>
          </div>
        </div>
      </div>

      <section class="space-y-2 px-2.5 py-2">
        <div class="rounded border border-(--border-color) bg-(--card-bg) px-2 py-1">
          <div class="text-[11px] font-semibold text-(--text-muted) uppercase">
            {{ t('inspector.signal') }}
          </div>
          <div class="mt-1 flex flex-wrap items-center gap-1.5">
            <span class="font-mono text-[10px] text-(--text-disabled)">{{
              selectedExposed.dtype
            }}</span>
            <span class="font-mono text-[10px] text-(--text-disabled)"
              >[{{ selectedExposed.dim?.join(',') || '-' }}]</span
            >
            <span v-if="selectedExposed.unit" class="text-[10px] text-(--text-muted)">{{
              selectedExposed.unit
            }}</span>
          </div>
          <MarkdownDescription
            v-if="selectedExposed.description"
            :key="selectedPath ?? undefined"
            class="mt-1 text-[10px] leading-4 text-(--text-muted)"
            :source="selectedExposed.description"
          />
        </div>
      </section>
    </template>

    <EffectCatalogSection v-else-if="effectRows.length" :rows="effectRows" />

    <div
      v-else
      class="flex flex-1 flex-col items-center justify-center gap-2 px-2.5 py-12 text-center text-(--text-muted)"
    >
      <Box class="h-8 w-8 opacity-30" />
      <div class="text-[11px] font-medium">{{ t('inspector.noSelection') }}</div>
      <div class="text-[10px]">{{ t('inspector.noSelectionHint') }}</div>
    </div>
  </div>
</template>
