<script setup lang="ts">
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

const expandedCategories = ref(new Set(['y', 'x', 'u', 'effect']))

const activeSourceId = computed(() => catalogStore.activeSourceId ?? '')
const currentPrimaryBatch = computed(
  () =>
    catalogStore.primaryBatchBySource[activeSourceId.value] ?? catalogStore.activeBatches[0] ?? 0,
)

async function activateSource(sourceId: string) {
  await catalogStore.setActiveSource(sourceId)
  const range = catalogStore.activeTimeRange
  if (!seriesStore.queryWindow) {
    seriesStore.setQueryWindow({ start: range.min, end: range.max })
  }
}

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

function toggleCategory(category: string) {
  const next = new Set(expandedCategories.value)
  if (next.has(category)) {
    next.delete(category)
  } else {
    next.add(category)
  }
  expandedCategories.value = next
}

function setPrimaryBatch(value: string) {
  catalogStore.setPrimaryBatch(activeSourceId.value, Number(value))
}

function variableGroupDisplay(name: string) {
  return formatPathDisplay(name)
}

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

function pickVariableColumns(variable: VariableNode[] | VariableNode): string[] {
  if (Array.isArray(variable)) {
    return variable
      .map((item: VariableNode) => item.path)
      .filter((path): path is string => Boolean(path))
  }

  return variable.path ? [variable.path] : []
}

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
  <aside class="panel-surface flex min-h-0 flex-col rounded-lg">
    <div class="border-b border-(--border-color) px-4 py-3">
      <div class="flex flex-col items-start justify-between gap-3">
        <div>
          <h2 class="tool-label">{{ t('sourceLibrary.title') }}</h2>
          <p class="mt-1 text-sm text-(--text-secondary)">
            {{ t('sourceLibrary.description') }}
          </p>
        </div>
        <BaseStatBadge>{{
          t('common.sourcesCount', { count: catalogStore.catalog.length })
        }}</BaseStatBadge>
      </div>
    </div>

    <div class="min-h-0 flex-1 scrollbar-thin overflow-y-auto">
      <div class="border-b border-(--border-color) p-3">
        <div class="space-y-2">
          <button
            v-for="source in catalogStore.catalog"
            :key="source.id"
            class="w-full rounded-md border px-3 py-2 text-left transition-colors"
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
                  class="text-clamp-2 break-anywhere text-sm font-semibold text-(--text-primary)"
                  :title="source.name"
                >
                  {{ source.name }}
                </div>
                <div class="mt-1 text-xs text-(--text-muted)">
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
              <BaseStatBadge v-else-if="source.metadata?.live" tone="accent">
                {{ t('common.live') }}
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

      <div v-if="catalogStore.activeSource" class="space-y-2 p-2">
        <section class="rounded-md border border-(--border-color) bg-(--card-bg)">
          <div class="border-b border-(--border-color) px-3 py-3">
            <div class="flex items-start justify-between gap-3">
              <div class="min-w-0 flex-1">
                <h3
                  class="text-clamp-2 break-anywhere text-sm font-semibold text-(--text-primary)"
                  :title="catalogStore.activeSource.summary.name"
                >
                  {{ catalogStore.activeSource.summary.name }}
                </h3>
                <p class="mt-1 text-xs text-(--text-muted)">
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

          <div class="space-y-4 px-3 py-3">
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
          class="rounded-md border border-(--border-color) bg-(--card-bg)"
        >
          <button
            class="flex w-full items-center justify-between border-b border-(--border-color) px-3 py-2.5 text-left"
            @click="toggleCategory(category)"
          >
            <span class="text-sm font-medium text-(--text-primary)">{{
              categoryLabel(category)
            }}</span>
            <ChevronDown
              class="h-4 w-4 text-(--text-muted) transition-transform"
              :class="expandedCategories.has(category) ? 'rotate-180' : ''"
            />
          </button>

          <div v-if="expandedCategories.has(category)" class="divide-y divide-(--border-color)">
            <article v-for="(variable, name) in group" :key="name" class="px-3 py-3">
              <div class="space-y-2">
                <div v-if="Array.isArray(variable)" class="mb-1 min-w-0" :title="String(name)">
                  <p
                    class="text-clamp-2 break-anywhere text-sm font-semibold text-(--text-primary)"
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
                  class="flex items-start justify-between gap-3 rounded-md border border-(--border-color) bg-(--card-bg-soft) px-2.5 py-2"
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
