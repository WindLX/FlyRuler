<script setup lang="ts">
/**
 * 数据源库面板：列出目录中的数据源与变量树，切换数据源、主批次并把变量加入对比篮。
 */
import { computed, ref } from 'vue'
import { ChevronDown, DatabaseZap, Plus } from 'lucide-vue-next'
import { useI18n } from 'vue-i18n'

import BaseButton from '../base/BaseButton.vue'
import BaseEmptyState from '../base/BaseEmptyState.vue'
import BaseSelect from '../base/BaseSelect.vue'
import BaseStatBadge from '../base/BaseStatBadge.vue'

import { useCatalogStore } from '@/stores/catalogStore'
import { useSeriesStore } from '@/stores/seriesStore'
import { useUiStore } from '@/stores/uiStore'
import type { VariableNode } from '@/types'
import { formatPathDisplay } from '@/utils/display'
import { formatRangeLabel } from '@/utils/format'

const catalogStore = useCatalogStore()
const seriesStore = useSeriesStore()
const uiStore = useUiStore()
const { t } = useI18n()

/** 默认展开的变量分类（`x`/`xd`/`y`/`u`/`p`/`effect` 中的四个常见项）。 */
const expandedCategories = ref(new Set(['y', 'x', 'u', 'effect']))

const activeSourceId = computed(() => catalogStore.activeSourceId ?? '')
/** 当前数据源的主批次，回退到第一个批次。 */
const currentPrimaryBatch = computed(
  () =>
    catalogStore.primaryBatchBySource[activeSourceId.value] ?? catalogStore.activeBatches[0] ?? 0,
)

/**
 * 切换当前数据源；若尚未设置查询时间窗，则用新数据源的时间范围初始化。
 */
async function activateSource(sourceId: string) {
  await catalogStore.setActiveSource(sourceId)
  const range = catalogStore.activeTimeRange
  if (!seriesStore.queryWindow) {
    seriesStore.setQueryWindow({ start: range.min, end: range.max })
  }
}

/** 把变量分类键翻译成界面文案，未知分类原样返回。 */
function categoryLabel(category: string) {
  return (
    {
      x: t('sourceLibrary.category.x'),
      xd: t('sourceLibrary.category.xd'),
      y: t('sourceLibrary.category.y'),
      u: t('sourceLibrary.category.u'),
      p: t('sourceLibrary.category.p'),
      effect: t('sourceLibrary.category.effect'),
    }[category] ?? category
  )
}

/** 展开/收起某个变量分类。 */
function toggleCategory(category: string) {
  const next = new Set(expandedCategories.value)
  if (next.has(category)) {
    next.delete(category)
  } else {
    next.add(category)
  }
  expandedCategories.value = next
}

/** 设置当前数据源的主批次（下拉值为字符串，这里转成数字）。 */
function setPrimaryBatch(value: string) {
  catalogStore.setPrimaryBatch(activeSourceId.value, Number(value))
}

/** 变量分组的路径展示。 */
function variableGroupDisplay(name: string) {
  return formatPathDisplay(name)
}

/**
 * 把变量节点（单个或数组）展开成可渲染条目，索引变量用 `名字+索引` 作为回退标签。
 */
function variableEntries(name: string, variable: VariableNode[] | VariableNode) {
  if (Array.isArray(variable)) {
    return variable.map((item) => {
      const fallbackLabel = `${name}${item.index ?? ''}`
      return {
        key: fallbackLabel,
        node: item as VariableNode,
        path: formatPathDisplay(item.path ?? fallbackLabel),
      }
    })
  }

  return [
    {
      key: name,
      node: variable,
      path: formatPathDisplay(variable.path ?? name),
    },
  ]
}

/** 取出变量（或变量数组）对应的列名，即后端契约中的 `category:path[index]`。 */
function pickVariableColumns(variable: VariableNode[] | VariableNode): string[] {
  if (Array.isArray(variable)) {
    return variable
      .map((item: VariableNode) => item.path)
      .filter((path): path is string => Boolean(path))
  }

  return variable.path ? [variable.path] : []
}

/** 以当前主批次把变量加入对比篮并提示。 */
function addPrimaryBatch(variable: VariableNode[] | VariableNode) {
  const columns = pickVariableColumns(variable)
  const selections = columns.map((column) => ({
    sourceId: activeSourceId.value,
    batch: currentPrimaryBatch.value,
    column,
  }))
  seriesStore.addToBasket(selections)
  uiStore.pushToast({
    title: t('sourceLibrary.sourceAddedTitle'),
    description: t('sourceLibrary.sourceAddedDescription', {
      count: selections.length,
      batch: currentPrimaryBatch.value,
    }),
    tone: 'success',
  })
}
</script>

<template>
  <aside class="panel-surface flex min-h-0 flex-col">
    <div class="flex h-6.5 items-center justify-between border-b border-(--border-color) px-2">
      <div class="flex min-w-0 items-center gap-2">
        <h2 class="tool-label">{{ t('sourceLibrary.title') }}</h2>
        <BaseStatBadge>{{
          t('common.sourcesCount', { count: catalogStore.catalog.length })
        }}</BaseStatBadge>
      </div>
    </div>

    <div class="min-h-0 flex-1 scrollbar-thin overflow-y-auto">
      <div class="border-b border-(--border-color) p-1.5">
        <div class="space-y-1">
          <button
            v-for="source in catalogStore.catalog"
            :key="source.id"
            class="w-full rounded-[3px] border px-2 py-1 text-left transition-colors"
            :class="
              source.id === catalogStore.activeSourceId
                ? 'border-(--accent) bg-(--accent-soft)'
                : 'border-(--border-color) bg-(--card-bg) hover:border-(--border-strong)'
            "
            @click="activateSource(source.id)"
          >
            <div class="flex items-start justify-between gap-3">
              <div class="min-w-0 flex-1">
                <div
                  class="text-clamp-2 break-anywhere text-[11px] font-semibold text-(--text-primary)"
                  :title="source.name"
                >
                  {{ source.name }}
                </div>
                <div class="text-[10px] text-(--text-muted)">
                  {{ source.metadata?.backend ?? t('common.unknownBackend') }}
                  <template v-if="source.metadata?.n_x !== undefined">
                    ·
                    {{
                      t('sourceLibrary.varStats', {
                        n_x: source.metadata.n_x ?? 0,
                        n_u: source.metadata.n_u ?? 0,
                        n_y: source.metadata.n_y ?? 0,
                      })
                    }}
                  </template>
                </div>
              </div>
              <BaseStatBadge v-if="catalogStore.loadedSources[source.id]" tone="success">
                {{ t('common.loaded') }}
              </BaseStatBadge>
            </div>
          </button>

          <BaseEmptyState
            v-if="catalogStore.catalog.length === 0 && !catalogStore.loading"
            :title="t('sourceLibrary.emptyTitle')"
            :description="t('sourceLibrary.emptyDescription')"
          >
            <template #icon>
              <DatabaseZap class="h-5 w-5 text-(--text-muted)" />
            </template>
          </BaseEmptyState>
        </div>
      </div>

      <div v-if="catalogStore.activeSource" class="space-y-1 p-1.5">
        <section class="rounded-[3px] border border-(--border-color) bg-(--card-bg)">
          <div class="border-b border-(--border-color) px-2 py-1.5">
            <div class="flex items-start justify-between gap-3">
              <div class="min-w-0 flex-1">
                <h3
                  class="text-clamp-2 break-anywhere text-[11px] font-semibold text-(--text-primary)"
                  :title="catalogStore.activeSource.summary.name"
                >
                  {{ catalogStore.activeSource.summary.name }}
                </h3>
                <p class="text-[10px] text-(--text-muted)">
                  {{ t('common.batchesCount', { count: catalogStore.activeBatches.length }) }} ·
                  {{
                    t('common.columnsCount', {
                      count: catalogStore.activeStructure?.columns.length ?? 0,
                    })
                  }}
                </p>
              </div>
              <BaseStatBadge tone="accent">
                {{
                  formatRangeLabel(
                    catalogStore.activeTimeRange.min,
                    catalogStore.activeTimeRange.max,
                  )
                }}
              </BaseStatBadge>
            </div>
          </div>

          <div class="px-2 py-1.5">
            <BaseSelect
              :model-value="String(currentPrimaryBatch)"
              :label="t('sourceLibrary.primaryBatch')"
              @update:model-value="setPrimaryBatch"
            >
              <option
                v-for="batch in catalogStore.activeBatches"
                :key="batch"
                :value="String(batch)"
              >
                {{ t('sourceLibrary.batchLabel', { batch }) }}
              </option>
            </BaseSelect>
          </div>
        </section>

        <section
          v-for="(group, category) in catalogStore.activeVariables"
          :key="category"
          class="rounded-[3px] border border-(--border-color) bg-(--card-bg)"
        >
          <button
            class="flex h-6.5 w-full items-center justify-between border-b border-(--border-color) px-2 text-left"
            @click="toggleCategory(category)"
          >
            <span class="text-[11px] font-medium text-(--text-primary)">{{
              categoryLabel(category)
            }}</span>
            <ChevronDown
              class="h-4 w-4 text-(--text-muted) transition-transform"
              :class="expandedCategories.has(category) ? 'rotate-180' : ''"
            />
          </button>

          <div v-if="expandedCategories.has(category)" class="divide-y divide-(--border-color)">
            <article v-for="(variable, name) in group" :key="name" class="px-2 py-1.5">
              <div class="space-y-1">
                <div v-if="Array.isArray(variable)" class="mb-1 min-w-0" :title="String(name)">
                  <p
                    class="text-clamp-2 break-anywhere text-[11px] font-semibold text-(--text-primary)"
                  >
                    {{ variableGroupDisplay(String(name)).leaf }}
                  </p>
                  <p
                    v-if="variableGroupDisplay(String(name)).context"
                    class="mono text-clamp-2 break-anywhere mt-1 text-[11px] text-(--text-muted)"
                  >
                    {{ variableGroupDisplay(String(name)).context }}
                  </p>
                </div>

                <div
                  v-for="entry in variableEntries(String(name), variable)"
                  :key="entry.key"
                  class="flex items-start justify-between gap-2 rounded-[3px] border border-(--border-color) bg-(--card-bg-soft) px-1.5 py-1"
                  :title="entry.path.full"
                >
                  <div class="flex min-w-0 flex-1 flex-col">
                    <p
                      class="text-clamp-2 break-anywhere text-sm font-semibold text-(--text-primary)"
                    >
                      {{ entry.path.leaf }}
                    </p>
                    <p
                      v-if="entry.path.context"
                      class="mono text-clamp-2 break-anywhere mt-1 text-xs text-(--text-muted)"
                    >
                      {{ entry.path.context }}
                    </p>
                  </div>
                  <div class="flex shrink-0 flex-wrap items-center justify-center gap-1">
                    <BaseButton size="sm" tone="default" @click="addPrimaryBatch(entry.node)">
                      <Plus class="h-3.5 w-3.5" />
                      {{ t('sourceLibrary.addBasket') }}
                    </BaseButton>
                  </div>
                </div>
              </div>
            </article>
          </div>
        </section>
      </div>
    </div>
  </aside>
</template>
