<script setup lang="ts">
/** 两级浏览：紧凑 source 目录与当前 source/batch 的虚拟变量列表。 */
import { computed, shallowRef, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import {
  ChevronRight,
  FileChartColumn,
  Folder,
  Database,
  Braces,
  Activity,
  Clock3,
  ArrowDownToLine,
  ArrowUpFromLine,
  SlidersHorizontal,
  Zap,
  Box,
} from 'lucide-vue-next'
import { MetaCard, type MetaChip } from '@ui'
import { useCatalogStore } from '@/stores/catalogStore'
import { useChartStore } from '@/stores/chartStore'
import { useSeriesStore } from '@/stores/seriesStore'
import { useArtifactStore } from '@/stores/artifactStore'
import { useStudioStore } from '@/stores/studioStore'
import type { ColumnPortMatch } from '@/types'
import { useUiStore } from '@/stores/uiStore'
import { buildCategoryTree, filterCategoryTree, type VariableGroup } from '@/utils/variableTree'
import { curveKey } from '@/types/view'
import VirtualList from './VirtualList.vue'
import { resourceRootDisplayName } from '@/utils/resourceLabels'

const catalog = useCatalogStore()
const charts = useChartStore()
const series = useSeriesStore()
const artifacts = useArtifactStore()
const studio = useStudioStore()
const ui = useUiStore()
const { t } = useI18n()
const sourceSearch = shallowRef('')
const variableSearch = shallowRef('')
const expanded = shallowRef(new Set<string>(['category:x']))
const sources = computed(() =>
  catalog.catalog.filter((source) =>
    `${source.id} ${source.name}`.toLowerCase().includes(sourceSearch.value.trim().toLowerCase()),
  ),
)
function rootLabel(rootId: string | undefined) {
  const root = studio.roots.find((item) => item.id === rootId)
  return resourceRootDisplayName(root) || t('sourceLibrary.unknownRoot')
}
const sourceRows = computed(() => {
  const result: { id: string; height: number; label: string; title?: string; source?: string }[] =
    []
  let directory: string | undefined
  for (const source of [...sources.value].sort((a, b) =>
    `${a.rootId ?? ''}/${a.relativePath ?? a.id}`.localeCompare(
      `${b.rootId ?? ''}/${b.relativePath ?? b.id}`,
    ),
  )) {
    const relativePath = source.relativePath ?? source.id
    const parts = relativePath.split(/[\\/]/)
    const parent = parts.slice(0, -1).join('/')
    const directoryKey = `${source.rootId ?? ''}:${parent}`
    if (directoryKey !== directory) {
      directory = directoryKey
      const root = studio.roots.find((item) => item.id === source.rootId)
      result.push({
        id: `dir:${directoryKey}`,
        height: 28,
        label: `${rootLabel(source.rootId)}${parent ? `/${parent}` : ''}`,
        title: root?.path,
      })
    }
    const root = studio.roots.find((item) => item.id === source.rootId)
    result.push({
      id: source.id,
      source: source.id,
      height: 30,
      label: `${rootLabel(source.rootId)} / ${relativePath}`,
      title: source.path ?? root?.path ?? source.id,
    })
  }
  return result
})
const tree = computed(() =>
  filterCategoryTree(
    buildCategoryTree(catalog.activeStructure?.columns ?? []),
    variableSearch.value,
  ),
)
type Row = {
  id: string
  height: number
  kind: 'category' | 'group' | 'leaf'
  category?: string
  count?: number
  group?: VariableGroup
  column?: string
  label: string
}
const rows = computed(() => {
  const result: Row[] = []
  for (const category of tree.value) {
    const id = `category:${category.category}`
    result.push({
      id,
      height: 36,
      kind: 'category',
      category: category.category,
      count: category.columnCount,
      label: category.category,
    })
    if (!expanded.value.has(id) && !variableSearch.value) continue
    for (const group of category.groups) {
      const groupId = `${id}:${group.name}`
      result.push({
        id: groupId,
        height: port(group)?.description ? 90 : port(group) ? 68 : 48,
        kind: 'group',
        group,
        label: group.name,
      })
      if (group.leaves.length > 1 && (expanded.value.has(groupId) || variableSearch.value)) {
        for (const leaf of group.leaves)
          result.push({
            id: leaf.column,
            height: 30,
            kind: 'leaf',
            group,
            column: leaf.column,
            label: `[${leaf.index}]`,
          })
      }
    }
  }
  return result
})
const selectedKeys = computed(
  () =>
    new Map(
      charts.charts
        .filter((chart) => charts.selectedChartIds.has(chart.id))
        .map((chart) => [chart.id, new Set(chart.curveStyles.map((style) => style.curveKey))]),
    ),
)
function selected(column: string) {
  const id = catalog.activeSourceId
  const batches = id ? (catalog.selectedBatchesBySource[id] ?? []) : []
  return Boolean(
    id &&
    batches.length &&
    selectedKeys.value.size &&
    [...selectedKeys.value.values()].every((keys) =>
      batches.every((batch) => keys.has(curveKey(id, batch, column))),
    ),
  )
}
function toggle(id: string) {
  const next = new Set(expanded.value)
  if (next.has(id)) next.delete(id)
  else next.add(id)
  expanded.value = next
}
function port(group?: VariableGroup) {
  return group &&
    catalog.activeSourceId &&
    artifacts.confidenceFor(catalog.activeSourceId, group.leaves[0]!.column) === 'exact'
    ? artifacts.portFor(catalog.activeSourceId, group.leaves[0]!.column)
    : undefined
}
function exactMatch(
  column: string,
):
  | (ColumnPortMatch & Required<Pick<ColumnPortMatch, 'modelResourceId' | 'modelIdentity'>>)
  | undefined {
  const sourceId = catalog.activeSourceId
  const match = sourceId ? artifacts.matchesBySource[sourceId]?.[column] : undefined
  if (!match || match.confidence !== 'exact' || !match.modelResourceId || !match.modelIdentity)
    return undefined
  return match as ColumnPortMatch &
    Required<Pick<ColumnPortMatch, 'modelResourceId' | 'modelIdentity'>>
}
function locate(column: string) {
  const match = exactMatch(column)
  if (!match) return
  studio.locateModelPort({
    resourceId: match.modelResourceId,
    identity: match.modelIdentity,
    portPath: match.portPath,
  })
}
function chips(group?: VariableGroup): MetaChip[] {
  const current = port(group)
  if (!current) return []
  const items: MetaChip[] = [
    { text: current.dtype || '', mono: true },
    { text: `[${current.dim?.join(',') ?? ''}]`, mono: true },
  ]
  if (current.unit) items.push({ text: current.unit })
  if (current.manifold) items.push({ text: current.manifold, tone: 'warning' })
  return items
}
const categoryIcons = {
  x: Activity,
  xd: Clock3,
  y: ArrowUpFromLine,
  u: ArrowDownToLine,
  p: SlidersHorizontal,
  effect: Zap,
}
function categoryIcon(category: string) {
  return categoryIcons[category as keyof typeof categoryIcons] ?? Box
}
function categoryLabel(category: string) {
  return ['x', 'xd', 'y', 'u', 'p', 'effect'].includes(category)
    ? t(`sourceLibrary.category.${category}`)
    : category
}
watch(
  () => catalog.activeSourceId,
  (id) => {
    if (id) void artifacts.ensure(id)
  },
  { immediate: true },
)
async function activate(id: string) {
  try {
    await catalog.setActiveSource(id)
    await artifacts.ensure(id)
  } catch (cause) {
    ui.pushToast({ title: cause instanceof Error ? cause.message : String(cause), tone: 'danger' })
  }
}
async function add(columns: string[]) {
  const id = catalog.activeSourceId
  if (!id) return
  try {
    await catalog.ensureSourceLoaded(id)
    if (!charts.selectionCount) charts.addChart()
    const selections = (catalog.selectedBatchesBySource[id] ?? []).flatMap((batch) =>
      columns.map((column) => ({ sourceId: id, batch, column })),
    )
    if (columns.every(selected)) {
      for (const chartId of [...charts.selectedChartIds])
        for (const selection of selections)
          charts.removeCurveFromChart(chartId, curveKey(id, selection.batch, selection.column))
    } else {
      const refs = series.ensureCurveRefs(selections)
      series.ensureRuns(selections)
      charts.addCurvesToSelected(refs.map((ref) => ref.key))
    }
  } catch (cause) {
    ui.pushToast({ title: cause instanceof Error ? cause.message : String(cause), tone: 'danger' })
  }
}
</script>

<template>
  <aside data-testid="source-library" class="source-browser">
    <header class="browser-header">
      <Database :size="15" class="text-(--accent)" /><strong>{{ t('common.sources') }}</strong
      ><span>{{ sources.length }}</span>
    </header>
    <div class="browser-search">
      <input
        v-model="sourceSearch"
        type="search"
        data-testid="source-search"
        :placeholder="t('workbench.sourceSearch')"
        :aria-label="t('workbench.sourceSearch')"
      />
    </div>
    <VirtualList :rows="sourceRows" class="source-list">
      <template #default="{ index }">
        <button
          v-if="sourceRows[index]!.source"
          class="source-row"
          :class="{ active: catalog.activeSourceId === sourceRows[index]!.source }"
          data-testid="source-toggle"
          :title="sourceRows[index]!.title"
          @click="activate(sourceRows[index]!.source!)"
        >
          <FileChartColumn :size="14" /><span>{{ sourceRows[index]!.label }}</span>
        </button>
        <div v-else class="source-directory" :title="sourceRows[index]!.label">
          <Folder :size="13" /><span>{{ sourceRows[index]!.label }}</span>
        </div>
      </template>
    </VirtualList>
    <header class="browser-header border-t border-(--border-color)">
      <Braces :size="15" class="text-(--accent)" /><strong>{{ t('workbench.variables') }}</strong
      ><span>{{ catalog.activeStructure?.columns.length ?? 0 }}</span>
    </header>
    <div class="browser-search">
      <input
        v-model="variableSearch"
        type="search"
        data-testid="variable-search"
        :placeholder="t('workbench.variableSearch')"
        :aria-label="t('workbench.variableSearch')"
      />
    </div>
    <div v-if="catalog.activeBatches.length > 1" class="batch-list">
      <button
        v-for="batch in catalog.activeBatches"
        :key="batch"
        :class="{
          active: catalog.selectedBatchesBySource[catalog.activeSourceId!]?.includes(batch),
        }"
        :aria-pressed="catalog.selectedBatchesBySource[catalog.activeSourceId!]?.includes(batch)"
        @click="catalog.toggleBatchSelection(catalog.activeSourceId!, batch)"
      >
        Batch {{ batch }}
      </button>
    </div>
    <p v-if="!sources.length" class="browser-empty">{{ t('sourceLibrary.noResultTitle') }}</p>
    <p v-if="catalog.error" class="browser-empty text-(--danger)">{{ catalog.error }}</p>
    <VirtualList :rows="rows" class="flex-1" data-testid="variable-list">
      <template #default="{ index }">
        <button
          v-if="rows[index]!.kind === 'category'"
          class="variable-category"
          @click="toggle(rows[index]!.id)"
        >
          <ChevronRight
            :size="13"
            :class="{ 'rotate-90': expanded.has(rows[index]!.id) || variableSearch }"
          /><component
            :is="categoryIcon(rows[index]!.category!)"
            :size="14"
            class="category-icon"
          /><strong>{{ categoryLabel(rows[index]!.category!) }}</strong
          ><small class="category-tag">{{ rows[index]!.category!.toUpperCase() }}</small
          ><span>{{ rows[index]!.count }}</span>
        </button>
        <div
          v-else-if="rows[index]!.kind === 'group'"
          class="variable-group"
          :class="{ active: rows[index]!.group!.leaves.some((leaf) => selected(leaf.column)) }"
        >
          <button
            class="variable-card"
            data-testid="variable-leaf"
            :data-column="
              rows[index]!.group!.leaves.length === 1
                ? rows[index]!.group!.leaves[0]!.column
                : undefined
            "
            :aria-expanded="
              rows[index]!.group!.leaves.length > 1
                ? expanded.has(rows[index]!.id) || Boolean(variableSearch)
                : undefined
            "
            :title="rows[index]!.label"
            @click="
              rows[index]!.group!.leaves.length === 1
                ? add([rows[index]!.group!.leaves[0]!.column])
                : toggle(rows[index]!.id)
            "
          >
            <MetaCard
              density="comfortable"
              :title="rows[index]!.label"
              :chips="chips(rows[index]!.group)"
              :description="
                port(rows[index]!.group)?.description ??
                artifacts.warningsFor(catalog.activeSourceId ?? '')[0] ??
                t('sourceLibrary.noExactModelLink')
              "
            />
            <ChevronRight
              v-if="rows[index]!.group!.leaves.length > 1"
              class="variable-card-arrow"
              :size="14"
              :class="{ 'rotate-90': expanded.has(rows[index]!.id) || variableSearch }"
            />
          </button>
          <button
            v-if="
              rows[index]!.group!.leaves.length === 1 &&
              exactMatch(rows[index]!.group!.leaves[0]!.column)
            "
            class="locate-model"
            :aria-label="t('inspector.locateModelPort')"
            @click="locate(rows[index]!.group!.leaves[0]!.column)"
          >
            ↗ {{ t('inspector.locateModelPort') }}
          </button>
        </div>
        <div v-else class="variable-component-row">
          <button
            type="button"
            class="variable-component"
            :class="{ active: selected(rows[index]!.column!) }"
            data-testid="variable-leaf"
            :data-column="rows[index]!.column"
            :title="rows[index]!.column"
            @click="add([rows[index]!.column!])"
          >
            <span class="component-mark" /><span>{{ rows[index]!.label }}</span>
          </button>
          <button
            v-if="exactMatch(rows[index]!.column!)"
            class="locate-model"
            :aria-label="t('inspector.locateModelPort')"
            @click="locate(rows[index]!.column!)"
          >
            ↗
          </button>
        </div>
      </template>
    </VirtualList>
  </aside>
</template>
