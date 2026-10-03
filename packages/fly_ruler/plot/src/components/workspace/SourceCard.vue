<script setup lang="ts">
/**
 * 数据源卡：一个记录文件一张卡。
 *
 * 卡头展示文件名、场景相对路径与可直接判断来源的元数据（后端、执行顺序、列数、批次数、时间跨度、
 * 数据量），卡体在展开后展示批次选择与由 `metadata.columns` 推导的变量树。
 * 这样用户在挑选变量之前就能分辨「这份记录来自哪个编译产物、覆盖哪些量」。
 */
import { computed } from 'vue'
import {
  AlertCircle,
  CheckCircle2,
  ChevronRight,
  LoaderCircle,
  RefreshCw,
  TriangleAlert,
  Unlink,
} from 'lucide-vue-next'

import { BaseButton } from '@ui'
import { translate } from '@/i18n'
import type { ArtifactStatus, DataSourceSummary, FileStructure } from '@/types'
import type { ArtifactUiStatus } from '@/stores/artifactStore'
import { formatBytes, formatRangeLabel } from '@/utils/format'
import { buildCategoryTree, filterCategoryTree, flattenColumns } from '@/utils/variableTree'
import VariableTree from './VariableTree.vue'

const props = defineProps<{
  /** 目录里的数据源摘要。 */
  source: DataSourceSummary
  /** 是否展开卡体；搜索命中时无论该值如何都会展示变量树。 */
  expanded: boolean
  /** 已加载的结构信息（批次与时间跨度），未加载时缺省。 */
  structure?: FileStructure
  /** 结构信息是否正在加载。 */
  loadingStructure?: boolean
  /** 该数据源已选中的批次。 */
  selectedBatches: number[]
  /** 已出现在任一图表上的列名集合。 */
  selectedColumns: Set<string>
  /** 变量搜索关键字。 */
  search: string
  /** 产物关联状态。 */
  artifactStatus: ArtifactUiStatus
  /** 产物解析告警。 */
  artifactWarnings: string[]
  /** 列到模型端口的关联状态查询函数。 */
  confidenceOf: (column: string) => ArtifactStatus
  /** 列匹配到的端口短名查询函数。 */
  portLabelOf: (column: string) => string
}>()

const emit = defineEmits<{
  /** 请求展开或折叠卡体。 */
  toggle: []
  /** 请求把若干列加入当前选中的图表。 */
  add: [columns: string[]]
  /** 请求切换某个批次的选中状态。 */
  'toggle-batch': [batch: number]
  /** 请求重新加载该数据源（清缓存后重取结构与列）。 */
  refresh: []
}>()

/** 文件名，即相对路径的最后一段。 */
const fileName = computed(() => props.source.id.split('/').pop() ?? props.source.id)

/** 相对路径中除文件名以外的目录部分。 */
const directory = computed(() => {
  const segments = props.source.id.split('/')
  return segments.length > 1 ? segments.slice(0, -1).join('/') : ''
})

/** 结构信息里的列名；未加载时退回元数据里的列名。 */
const columns = computed(() => props.source.metadata?.columns ?? props.structure?.columns ?? [])

/** 变量树。 */
const tree = computed(() => buildCategoryTree(columns.value))

/** 应用搜索过滤后的变量树。 */
const filteredTree = computed(() => filterCategoryTree(tree.value, props.search))

/** 过滤后仍可见的列数。 */
const visibleColumns = computed(() => flattenColumns(filteredTree.value).length)

/** 后端名称，元数据缺失时显示未知。 */
const backendLabel = computed(
  () =>
    props.source.metadata?.backend ??
    props.source.metadata?.compiled_model?.backend ??
    translate('common.unknownBackend'),
)

/** 离散化步长（秒），缺失时缺省。 */
const stepLabel = computed(() => {
  const step = props.source.metadata?.dt ?? props.source.metadata?.compiled_model?.dt
  return typeof step === 'number' ? `dt ${step}` : ''
})

/** 执行顺序里的系统路径。 */
const executionOrder = computed(
  () =>
    props.source.metadata?.execution_order ??
    props.source.metadata?.compiled_model?.execution_order ??
    [],
)

/** 时间跨度标签，结构未加载时缺省。 */
const timeSpanLabel = computed(() =>
  props.structure
    ? formatRangeLabel(props.structure.time_range.min, props.structure.time_range.max)
    : '',
)

/** 是否展示卡体：展开状态或搜索命中时展示。 */
const bodyVisible = computed(() => props.expanded || props.search.trim().length > 0)

/** 产物关联徽标的展示文案。 */
const artifactLabel = computed(() => {
  switch (props.artifactStatus) {
    case 'loading':
      return translate('sourceLibrary.artifactResolving')
    case 'exact':
      return translate('sourceLibrary.artifactExact')
    case 'inferred':
      return translate('sourceLibrary.artifactInferred')
    case 'error':
      return translate('errors.loadArtifact')
    default:
      return translate('sourceLibrary.artifactUnlinked')
  }
})

/** 产物关联徽标对应的颜色类。 */
const artifactClass = computed(() => {
  switch (props.artifactStatus) {
    case 'exact':
      return 'bg-(--accent)/10 text-(--accent)'
    case 'inferred':
      return 'bg-(--warning)/10 text-(--warning)'
    case 'error':
      return 'bg-(--danger)/10 text-(--danger)'
    default:
      return 'bg-(--panel-muted) text-(--text-muted)'
  }
})

/**
 * 判断某批次是否已选中。
 *
 * @param batch 批次号。
 * @returns 已选中时返回 true。
 */
function isBatchSelected(batch: number): boolean {
  return props.selectedBatches.includes(batch)
}

/** 请求折叠或展开卡体。 */
function toggle(): void {
  emit('toggle')
}
</script>

<template>
  <article
    data-testid="source-card"
    :data-source-id="props.source.id"
    class="overflow-hidden rounded-md border bg-(--card-bg) shadow-(--shadow-soft) transition-colors"
    :class="props.expanded ? 'border-(--border-strong)' : 'border-(--border-color)'"
  >
    <header class="flex items-start gap-1.5 px-2 py-1.5">
      <button
        type="button"
        data-testid="source-toggle"
        class="flex min-w-0 flex-1 items-start gap-1.5 text-left"
        @click="toggle"
      >
        <ChevronRight
          :size="13"
          class="mt-0.5 shrink-0 text-(--text-muted) transition-transform"
          :class="props.expanded ? 'rotate-90' : ''"
        />
        <span class="min-w-0 flex-1">
          <span class="flex items-center gap-1.5">
            <span class="text-[11px] font-semibold wrap-anywhere text-(--text-primary)">{{
              fileName
            }}</span>
            <span
              class="shrink-0 rounded px-1 py-px text-[10px]"
              :class="artifactClass"
              :title="artifactLabel"
            >
              <LoaderCircle
                v-if="props.artifactStatus === 'loading'"
                :size="10"
                class="inline animate-spin"
              />
              <CheckCircle2
                v-else-if="props.artifactStatus === 'exact'"
                :size="10"
                class="inline"
              />
              <TriangleAlert
                v-else-if="props.artifactStatus === 'inferred'"
                :size="10"
                class="inline"
              />
              <AlertCircle v-else-if="props.artifactStatus === 'error'" :size="10" class="inline" />
              <Unlink v-else :size="10" class="inline" />
              <span class="ml-0.5 align-middle">{{ artifactLabel }}</span>
            </span>
          </span>
          <span
            v-if="directory"
            class="mono mt-0.5 block truncate text-[10px] text-(--text-disabled)"
            :title="props.source.id"
            >{{ directory }}</span
          >
        </span>
      </button>
      <BaseButton
        size="xs"
        tone="ghost"
        icon-only
        data-testid="source-refresh"
        :title="translate('common.reload')"
        @click="emit('refresh')"
      >
        <RefreshCw :size="12" />
      </BaseButton>
    </header>

    <div class="flex flex-wrap items-center gap-1 px-2 pb-1.5">
      <span class="rounded bg-(--card-bg-soft) px-1 py-px text-[10px] text-(--text-muted)">
        {{ backendLabel }}{{ stepLabel ? ` · ${stepLabel}` : '' }}
      </span>
      <span class="rounded bg-(--card-bg-soft) px-1 py-px text-[10px] text-(--text-muted)">
        {{ translate('sourceLibrary.columns') }} {{ columns.length }}
      </span>
      <span
        v-if="props.structure"
        class="rounded bg-(--card-bg-soft) px-1 py-px text-[10px] text-(--text-muted)"
      >
        {{ translate('sourceLibrary.batches') }} {{ props.structure.batches.length }}
      </span>
      <span
        v-if="timeSpanLabel"
        class="mono rounded bg-(--card-bg-soft) px-1 py-px text-[10px] text-(--text-muted)"
        :title="translate('sourceLibrary.timeSpan')"
        >{{ timeSpanLabel }}</span
      >
      <span class="rounded bg-(--card-bg-soft) px-1 py-px text-[10px] text-(--text-muted)">
        {{ formatBytes(props.source.size) }}
      </span>
      <span
        v-if="executionOrder.length > 0"
        class="rounded bg-(--card-bg-soft) px-1 py-px text-[10px] wrap-anywhere text-(--text-muted)"
        :title="`${translate('sourceLibrary.executionOrder')}: ${executionOrder.join(' → ')}`"
        >{{ translate('sourceLibrary.executionOrder') }} {{ executionOrder.length }}</span
      >
    </div>

    <div v-if="bodyVisible" class="border-t border-(--border-color) px-2 py-1.5">
      <div v-if="props.loadingStructure" class="py-2 text-center text-[11px] text-(--text-muted)">
        <LoaderCircle :size="12" class="inline animate-spin" />
        {{ translate('common.loading') }}
      </div>

      <template v-else>
        <div v-if="props.structure && props.structure.batches.length > 0" class="mb-1.5">
          <span class="tool-label">{{ translate('sourceLibrary.selectBatch') }}</span>
          <div class="mt-0.5 flex flex-wrap gap-1">
            <button
              v-for="batch in props.structure.batches"
              :key="batch"
              type="button"
              data-testid="batch-chip"
              :data-batch="batch"
              class="mono rounded border px-1.5 py-px text-[10px] transition-colors"
              :class="
                isBatchSelected(batch)
                  ? 'border-(--accent) bg-(--accent-soft) text-(--accent)'
                  : 'border-(--border-color) bg-(--card-bg) text-(--text-muted) hover:border-(--border-strong) hover:text-(--text-secondary)'
              "
              @click="emit('toggle-batch', batch)"
            >
              B{{ batch }}
            </button>
          </div>
        </div>

        <p
          v-if="props.artifactWarnings.length > 0"
          class="mb-1 flex items-start gap-1 text-[10px] text-(--warning)"
        >
          <TriangleAlert :size="11" class="mt-px shrink-0" />
          <span class="wrap-anywhere">{{ props.artifactWarnings.join('；') }}</span>
        </p>

        <p
          v-if="props.artifactStatus === 'unlinked'"
          class="mb-1 text-[10px] text-(--text-disabled)"
        >
          {{ translate('sourceLibrary.artifactUnlinkedHint') }}
        </p>

        <VariableTree
          v-if="visibleColumns > 0"
          :tree="filteredTree"
          :selected-columns="props.selectedColumns"
          :confidence-of="props.confidenceOf"
          :port-label-of="props.portLabelOf"
          @add="(cols) => emit('add', cols)"
        />
        <p v-else class="py-1 text-[11px] text-(--text-muted)">
          {{ props.search.trim() ? translate('sourceLibrary.noResultDescription') : '' }}
        </p>
      </template>
    </div>
  </article>
</template>
