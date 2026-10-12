/**
 * 数据源目录 store：维护目录列表、已加载数据源的变量树与时间范围，以及每个数据源的
 * 主批次与选中批次。
 */
import { defineStore } from 'pinia'
import { currentDocumentStoreId } from '@/composables/documentContext'
import { computed, ref } from 'vue'

import { getCatalog, getSourceStructure } from '@/api/client'
import { translate } from '@/i18n'
import type { DataSourceSummary, FileStructure, LoadedSource, VariableTree } from '@/types'

/**
 * 目录与数据源结构的状态容器（Pinia setup store）。
 *
 * state：`catalog` 目录摘要、`loadedSources` 已加载结构、`activeSourceId` 当前数据源、
 * `primaryBatchBySource`/`selectedBatchesBySource` 批次选择、`loading`/`error` 请求状态。
 * getters：`activeSource`/`activeStructure`/`activeVariables`/`activeBatches`/`activeTimeRange`。
 */
export function useCatalogStore(documentId = currentDocumentStoreId()) {
  return defineStore(`catalog:${documentId}`, () => {
    let activation = 0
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

    /**
     * 重新拉取数据源目录。
     *
     * @throws 透传请求错误，同时把消息写入 `error`。
     */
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

    /**
     * 按需加载并缓存数据源结构；首次加载时把第一个批次设为默认主批次与唯一选中批次。
     *
     * @param sourceId 数据源 id，必须已出现在 `catalog` 中。
     * @returns 该数据源的 `LoadedSource`（命中缓存时直接返回）。
     * @throws 数据源不在目录中，或结构请求失败。
     */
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
        // 默认选中首个批次，让用户在数据源卡上第一次点击变量就能立刻得到一条曲线。
        selectedBatchesBySource.value = {
          ...selectedBatchesBySource.value,
          [sourceId]: [defaultBatch],
        }

        return loaded
      } catch (cause) {
        error.value = cause instanceof Error ? cause.message : translate('errors.loadSource')
        throw cause
      } finally {
        loading.value = false
      }
    }

    /** 确保数据源已加载后，把它设为当前数据源。 */
    async function setActiveSource(sourceId: string) {
      const token = ++activation
      await ensureSourceLoaded(sourceId)
      if (token === activation) activeSourceId.value = sourceId
    }

    /** 设置某数据源的主批次（其余选中批次作为对比叠线）。 */
    function setPrimaryBatch(sourceId: string, batch: number) {
      primaryBatchBySource.value = {
        ...primaryBatchBySource.value,
        [sourceId]: batch,
      }
    }

    /** 切换某批次的选中状态；不允许清空，至少保留一个批次。 */
    function toggleBatchSelection(sourceId: string, batch: number) {
      const current = selectedBatchesBySource.value[sourceId] ?? []
      const next = current.includes(batch)
        ? current.filter((item) => item !== batch)
        : [...current, batch].sort((left, right) => left - right)

      selectedBatchesBySource.value = {
        ...selectedBatchesBySource.value,
        [sourceId]: next,
      }
    }

    /** 直接设置选中批次集合，去重并升序排列。 */
    function setSelectedBatches(sourceId: string, batches: number[]) {
      selectedBatchesBySource.value = {
        ...selectedBatchesBySource.value,
        [sourceId]: [...new Set(batches)].sort((left, right) => left - right),
      }
    }

    /** 数据文件变更后重取结构；数据源已从目录消失时清出缓存并回退到目录首项。 */
    async function reloadSource(sourceId: string) {
      const summary = catalog.value.find((item) => item.id === sourceId)
      if (!summary) {
        forgetSource(sourceId)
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

    function forgetSource(sourceId: string) {
      const next = { ...loadedSources.value }
      delete next[sourceId]
      loadedSources.value = next
      if (activeSourceId.value === sourceId) activeSourceId.value = catalog.value[0]?.id ?? null
    }

    async function hydrateWorkspace(snapshot: { runs: { sourceId: string; batch: number }[] }) {
      selectedBatchesBySource.value = {}
      for (const run of snapshot.runs) {
        await ensureSourceLoaded(run.sourceId)
        const current = selectedBatchesBySource.value[run.sourceId] ?? []
        selectedBatchesBySource.value[run.sourceId] = [...current, run.batch]
      }
      activeSourceId.value = snapshot.runs[0]?.sourceId ?? catalog.value[0]?.id ?? null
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
      forgetSource,
      setActiveSource,
      setPrimaryBatch,
      toggleBatchSelection,
      setSelectedBatches,
      hydrateWorkspace,
    }
  })()
}
