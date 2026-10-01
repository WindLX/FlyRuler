import { defineStore } from 'pinia'
import { computed, ref } from 'vue'

import { getCatalog, getSourceStructure } from '@/api/client'
import { translate } from '@/i18n'
import type { DataSourceSummary, FileStructure, LoadedSource, VariableTree } from '@/types'

export const useCatalogStore = defineStore('catalog', () => {
  const catalog = ref<DataSourceSummary[]>([])
  const loadedSources = ref<Record<string, LoadedSource>>({})
  const activeSourceId = ref<string | null>(null)
  const primaryBatchBySource = ref<Record<string, number>>({})
  const selectedBatchesBySource = ref<Record<string, number[]>>({})
  const loading = ref(false)
  const error = ref<string | null>(null)

  const activeSource = computed(() =>
    activeSourceId.value ? (loadedSources.value[activeSourceId.value] ?? null) : null,
  )

  const activeStructure = computed<FileStructure | null>(
    () => activeSource.value?.structure ?? null,
  )

  const activeVariables = computed<VariableTree>(() => activeStructure.value?.variables ?? {})
  const activeBatches = computed<number[]>(() => activeStructure.value?.batches ?? [])
  const activeTimeRange = computed(
    () =>
      activeStructure.value?.time_range ?? {
        min: 0,
        max: 100,
      },
  )

  async function loadCatalog() {
    loading.value = true
    error.value = null
    try {
      catalog.value = await getCatalog()
    } catch (cause) {
      error.value = cause instanceof Error ? cause.message : translate('errors.loadCatalog')
      throw cause
    } finally {
      loading.value = false
    }
  }

  async function ensureSourceLoaded(sourceId: string) {
    if (loadedSources.value[sourceId]) {
      return loadedSources.value[sourceId]
    }

    const summary = catalog.value.find((item) => item.id === sourceId)
    if (!summary) {
      throw new Error(translate('errors.unknownSource', { sourceId }))
    }

    loading.value = true
    error.value = null
    try {
      const structure = await getSourceStructure(sourceId)
      const loaded: LoadedSource = { summary, structure }
      loadedSources.value = {
        ...loadedSources.value,
        [sourceId]: loaded,
      }

      const defaultBatch = structure.batches[0] ?? 0
      primaryBatchBySource.value = {
        ...primaryBatchBySource.value,
        [sourceId]: defaultBatch,
      }
      selectedBatchesBySource.value = {
        ...selectedBatchesBySource.value,
        [sourceId]: structure.batches.slice(0, 1),
      }

      return loaded
    } catch (cause) {
      error.value = cause instanceof Error ? cause.message : translate('errors.loadSource')
      throw cause
    } finally {
      loading.value = false
    }
  }

  async function setActiveSource(sourceId: string) {
    await ensureSourceLoaded(sourceId)
    activeSourceId.value = sourceId
  }

  function setPrimaryBatch(sourceId: string, batch: number) {
    primaryBatchBySource.value = {
      ...primaryBatchBySource.value,
      [sourceId]: batch,
    }
  }

  function toggleBatchSelection(sourceId: string, batch: number) {
    const current = selectedBatchesBySource.value[sourceId] ?? []
    const next = current.includes(batch)
      ? current.filter((item) => item !== batch)
      : [...current, batch].sort((left, right) => left - right)

    selectedBatchesBySource.value = {
      ...selectedBatchesBySource.value,
      [sourceId]: next.length > 0 ? next : [batch],
    }
  }

  function setSelectedBatches(sourceId: string, batches: number[]) {
    selectedBatchesBySource.value = {
      ...selectedBatchesBySource.value,
      [sourceId]: [...new Set(batches)].sort((left, right) => left - right),
    }
  }

  async function reloadSource(sourceId: string) {
    const summary = catalog.value.find((item) => item.id === sourceId)
    if (!summary) {
      const next = { ...loadedSources.value }
      delete next[sourceId]
      loadedSources.value = next
      if (activeSourceId.value === sourceId) {
        activeSourceId.value = catalog.value[0]?.id ?? null
      }
      return
    }

    loading.value = true
    error.value = null
    try {
      const structure = await getSourceStructure(sourceId)
      loadedSources.value = {
        ...loadedSources.value,
        [sourceId]: { summary, structure },
      }
    } catch (cause) {
      error.value = cause instanceof Error ? cause.message : translate('errors.loadSource')
      throw cause
    } finally {
      loading.value = false
    }
  }

  async function hydrateWorkspace(snapshot: {
    activeSourceId?: string | null
    loadedSourceIds?: string[]
    primaryBatchBySource?: Record<string, number>
    selectedBatchesBySource?: Record<string, number[]>
  }) {
    const sourceIds = snapshot.loadedSourceIds ?? []
    for (const sourceId of sourceIds) {
      await ensureSourceLoaded(sourceId)
    }

    primaryBatchBySource.value = {
      ...primaryBatchBySource.value,
      ...(snapshot.primaryBatchBySource ?? {}),
    }
    selectedBatchesBySource.value = {
      ...selectedBatchesBySource.value,
      ...(snapshot.selectedBatchesBySource ?? {}),
    }

    const fallbackSourceId = snapshot.activeSourceId ?? sourceIds[0] ?? catalog.value[0]?.id ?? null
    if (fallbackSourceId) {
      await setActiveSource(fallbackSourceId)
    }
  }

  return {
    catalog,
    loadedSources,
    activeSourceId,
    primaryBatchBySource,
    selectedBatchesBySource,
    loading,
    error,
    activeSource,
    activeStructure,
    activeVariables,
    activeBatches,
    activeTimeRange,
    loadCatalog,
    ensureSourceLoaded,
    reloadSource,
    setActiveSource,
    setPrimaryBatch,
    toggleBatchSelection,
    setSelectedBatches,
    hydrateWorkspace,
  }
})
