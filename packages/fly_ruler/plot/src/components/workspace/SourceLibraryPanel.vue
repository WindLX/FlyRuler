<script setup lang="ts">
/**
 * 数据源面板：搜索 + 目录分组 + 一文件一卡。
 *
 * 交互约定：先新建并选中图表，再在左侧挑选变量，点击即加入选中图表。
 * 未选中图表时给出明确引导，而不是默默创建一张图；批次默认选中首个，
 * 因此「展开数据源 → 点变量」即可看到曲线。
 */
import { computed, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { FileSearch, Plus } from 'lucide-vue-next'

import { BaseButton, BaseEmptyState } from '@ui'
import { translate } from '@/i18n'
import { useArtifactStore } from '@/stores/artifactStore'
import { useCatalogStore } from '@/stores/catalogStore'
import { useChartStore } from '@/stores/chartStore'
import { useSeriesStore } from '@/stores/seriesStore'
import { useUiStore } from '@/stores/uiStore'
import { selectionFromCurveKey } from '@/utils/workspace'
import type { CurveSelection, DataSourceSummary } from '@/types'
import SourceCard from './SourceCard.vue'

/** 展开的数据源 id 的本地存储键，重启后保持折叠习惯。 */
const EXPANDED_STORAGE_KEY = 'fr-plot-expanded-sources'

const catalog = useCatalogStore()
const charts = useChartStore()
const series = useSeriesStore()
const artifacts = useArtifactStore()
const ui = useUiStore()
const { t } = useI18n()

const search = ref('')
const expandedIds = ref<string[]>(readExpanded())
const loadingStructures = ref<Record<string, boolean>>({})

/**
 * 读取本地存储的展开列表。
 *
 * @returns 已展开的数据源 id 列表；无记录或解析失败时为空数组。
 */
function readExpanded(): string[] {
  try {
    const raw = localStorage.getItem(EXPANDED_STORAGE_KEY)
    const parsed: unknown = raw ? JSON.parse(raw) : []
    return Array.isArray(parsed)
      ? parsed.filter((item): item is string => typeof item === 'string')
      : []
  } catch {
    return []
  }
}

watch(expandedIds, (value) => {
  try {
    localStorage.setItem(EXPANDED_STORAGE_KEY, JSON.stringify(value))
  } catch {
    // 存储不可用时忽略：展开状态只是界面偏好。
  }
})

/** 已出现在任一图表上的列名集合。 */
const selectedColumns = computed(() => {
  const columns = new Set<string>()
  for (const chart of charts.charts) {
    for (const style of chart.curveStyles) {
      const selection = selectionFromCurveKey(style.curveKey)
      if (selection) columns.add(selection.column)
    }
  }
  return columns
})

/** 搜索关键字（去空白、小写）。 */
const needle = computed(() => search.value.trim().toLowerCase())

/**
 * 判断某数据源是否命中搜索：匹配文件名、展示名、相对路径，或其中任一列名。
 *
 * @param source 数据源摘要。
 * @returns 命中时返回 true。
 */
function matchesSource(source: DataSourceSummary): boolean {
  if (!needle.value) return true
  if (source.id.toLowerCase().includes(needle.value)) return true
  if (source.name.toLowerCase().includes(needle.value)) return true
  const columns =
    source.metadata?.columns ?? catalog.loadedSources[source.id]?.structure.columns ?? []
  return columns.some((column) => column.toLowerCase().includes(needle.value))
}

/** 搜索过滤后的数据源。 */
const filteredSources = computed(() => catalog.catalog.filter(matchesSource))

/** 按目录分组后的数据源，用于左栏分区展示。 */
const directoryGroups = computed(() => {
  const groups = new Map<string, DataSourceSummary[]>()
  for (const source of filteredSources.value) {
    const segments = source.id.split('/')
    const directory = segments.length > 1 ? segments.slice(0, -1).join('/') : ''
    const bucket = groups.get(directory) ?? []
    bucket.push(source)
    groups.set(directory, bucket)
  }
  return [...groups.entries()]
    .map(([directory, sources]) => ({ directory, sources }))
    .sort((left, right) => left.directory.localeCompare(right.directory))
})

/** 面板整体是否为空目录。 */
const catalogEmpty = computed(() => catalog.catalog.length === 0)

/**
 * 判断数据源卡是否展开。
 *
 * @param sourceId 数据源 id。
 * @returns 已展开时返回 true。
 */
function isExpanded(sourceId: string): boolean {
  return expandedIds.value.includes(sourceId)
}

/**
 * 展开或折叠数据源卡；首次展开时按需加载结构与产物信息。
 *
 * @param sourceId 数据源 id。
 */
async function toggleSource(sourceId: string): Promise<void> {
  if (isExpanded(sourceId)) {
    expandedIds.value = expandedIds.value.filter((id) => id !== sourceId)
    return
  }

  expandedIds.value = [...expandedIds.value, sourceId]
  loadingStructures.value = { ...loadingStructures.value, [sourceId]: true }
  try {
    await catalog.ensureSourceLoaded(sourceId)
  } catch (cause) {
    series.warnings.push(
      `${sourceId}: ${cause instanceof Error ? cause.message : translate('errors.loadSource')}`,
    )
  } finally {
    loadingStructures.value = { ...loadingStructures.value, [sourceId]: false }
  }
  void artifacts.ensure(sourceId)
}

/**
 * 重新加载某个数据源的结构与产物信息。
 *
 * @param sourceId 数据源 id。
 */
async function refreshSource(sourceId: string): Promise<void> {
  loadingStructures.value = { ...loadingStructures.value, [sourceId]: true }
  try {
    await catalog.reloadSource(sourceId)
  } catch (cause) {
    series.warnings.push(
      `${sourceId}: ${cause instanceof Error ? cause.message : translate('errors.loadSource')}`,
    )
  } finally {
    loadingStructures.value = { ...loadingStructures.value, [sourceId]: false }
  }
  await artifacts.ensure(sourceId, { force: true })
}

/**
 * 切换某个批次的选中状态，未加载结构时先加载。
 *
 * @param sourceId 数据源 id。
 * @param batch 批次号。
 */
async function toggleBatch(sourceId: string, batch: number): Promise<void> {
  if (!catalog.loadedSources[sourceId]) {
    await catalog.ensureSourceLoaded(sourceId)
  }
  catalog.toggleBatchSelection(sourceId, batch)
}

/**
 * 取某列的关联状态（供数据源卡查询）。
 *
 * @param sourceId 数据源 id。
 * @param column 完整列名。
 * @returns 关联状态。
 */
function confidenceOf(sourceId: string, column: string) {
  return artifacts.confidenceFor(sourceId, column)
}

/**
 * 取某列匹配到的端口短名（供数据源卡查询）。
 *
 * @param sourceId 数据源 id。
 * @param column 完整列名。
 * @returns 端口短名；未匹配时为空串。
 */
function portLabelOf(sourceId: string, column: string): string {
  return artifacts.portFor(sourceId, column)?.name ?? ''
}

/**
 * 把若干列加入当前选中的图表。
 *
 * 批次取该数据源已选中的批次（默认首个）；结构已加载时校验列是否存在，
 * 缺失的列按旧行为写入告警而不是静默加入。
 *
 * @param sourceId 数据源 id。
 * @param columns 完整列名列表。
 */
function addColumns(sourceId: string, columns: string[]): void {
  if (columns.length === 0) return
  if (charts.selectionCount === 0) {
    series.warnings.push(translate('sourceLibrary.needChartHint'))
    return
  }

  const batches = catalog.selectedBatchesBySource[sourceId] ?? []
  if (batches.length === 0) {
    return
  }

  const structure = catalog.loadedSources[sourceId]?.structure
  const selections: CurveSelection[] = []
  for (const batch of batches) {
    for (const column of columns) {
      if (structure && !structure.columns.includes(column)) {
        const warning = `Missing curve: ${sourceId} [${batch}] ${column}`
        if (!series.warnings.includes(warning)) series.warnings.push(warning)
        continue
      }
      selections.push({ sourceId, batch, column })
    }
  }
  if (selections.length === 0) return

  const refs = series.ensureCurveRefs(selections)
  series.ensureRuns(selections)
  const { addedTo, skipped } = charts.addCurvesToSelected(refs.map((ref) => ref.key))

  if (addedTo.length === 0) {
    if (skipped > 0) {
      ui.pushToast({
        title: t('sourceLibrary.skippedTitle'),
        description: t('sourceLibrary.skippedDescription', { count: skipped }),
        tone: 'warning',
      })
    }
    return
  }

  ui.pushToast({
    title: t('sourceLibrary.addedTitle'),
    description:
      addedTo.length > 1
        ? t('sourceLibrary.multiChartAddedDescription', { count: addedTo.length })
        : t('sourceLibrary.addedDescription'),
    tone: 'success',
  })
}
</script>

<template>
  <aside data-testid="source-library" class="flex h-full min-h-0 flex-col bg-(--panel-bg)">
    <header class="border-b border-(--border-color) px-2 py-1.5">
      <div class="flex items-center gap-1.5">
        <FileSearch :size="13" class="text-(--accent)" />
        <h2 class="text-[11px] font-semibold text-(--text-primary)">
          {{ t('sourceLibrary.title') }}
        </h2>
        <span class="mono ml-auto text-[10px] text-(--text-disabled)">{{
          filteredSources.length
        }}</span>
      </div>
      <p class="mt-0.5 text-[10px] leading-4 text-(--text-muted)">
        {{ t('sourceLibrary.description') }}
      </p>
      <input
        v-model="search"
        type="search"
        data-testid="source-search"
        class="mt-1 w-full rounded border border-(--border-color) bg-(--card-bg) px-1.5 py-0.5 text-[11px] text-(--text-primary) outline-none placeholder:text-(--text-disabled) focus:border-(--accent)"
        :placeholder="t('sourceLibrary.searchPlaceholder')"
      />
      <div
        v-if="charts.selectionCount === 0"
        data-testid="need-chart"
        class="mt-1 flex items-start gap-1.5 rounded border border-(--accent)/40 bg-(--accent)/8 px-1.5 py-1"
      >
        <div class="min-w-0 flex-1">
          <p class="text-[10px] font-semibold text-(--accent)">
            {{ t('sourceLibrary.needChartTitle') }}
          </p>
          <p class="text-[10px] leading-4 text-(--text-muted)">
            {{ t('sourceLibrary.needChartHint') }}
          </p>
        </div>
        <BaseButton size="xs" tone="primary" @click="charts.addChart()">
          <Plus :size="12" />
          {{ t('common.createChart') }}
        </BaseButton>
      </div>
    </header>

    <div class="min-h-0 flex-1 overflow-y-auto px-2 py-1.5">
      <BaseEmptyState
        v-if="catalogEmpty"
        data-testid="source-empty"
        :title="t('sourceLibrary.emptyTitle')"
        :description="t('sourceLibrary.emptyDescription')"
      />
      <BaseEmptyState
        v-else-if="filteredSources.length === 0"
        data-testid="source-empty"
        :title="t('sourceLibrary.noResultTitle')"
        :description="t('sourceLibrary.noResultDescription')"
      />

      <div v-else class="flex flex-col gap-2">
        <section
          v-for="group in directoryGroups"
          :key="group.directory"
          class="flex flex-col gap-1"
        >
          <span class="tool-label truncate" :title="group.directory || undefined">
            {{ group.directory || t('common.sources') }}
          </span>
          <SourceCard
            v-for="source in group.sources"
            :key="source.id"
            :source="source"
            :expanded="isExpanded(source.id)"
            :structure="catalog.loadedSources[source.id]?.structure"
            :loading-structure="Boolean(loadingStructures[source.id])"
            :selected-batches="catalog.selectedBatchesBySource[source.id] ?? []"
            :selected-columns="selectedColumns"
            :search="search"
            :artifact-status="artifacts.statusFor(source.id)"
            :artifact-warnings="artifacts.warningsFor(source.id)"
            :confidence-of="(column) => confidenceOf(source.id, column)"
            :port-label-of="(column) => portLabelOf(source.id, column)"
            @toggle="toggleSource(source.id)"
            @refresh="refreshSource(source.id)"
            @toggle-batch="(batch) => toggleBatch(source.id, batch)"
            @add="(columns) => addColumns(source.id, columns)"
          />
        </section>
      </div>
    </div>
  </aside>
</template>
