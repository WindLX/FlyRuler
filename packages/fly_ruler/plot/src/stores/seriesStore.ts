import { defineStore } from 'pinia'
import { computed, ref } from 'vue'

import { querySeries } from '@/api/client'
import { translate } from '@/i18n'
import type { CompareBasketItem, CurveData, CurveKey, CurveRef, CurveSelection } from '@/types'
import { buildCurveLabel, createCurveKey, selectionFromCurveKey } from '@/utils/workspace'

const pendingLoads = new Map<string, Promise<void>>()

function createCacheKey(
  curveKey: string,
  timeRange: { start: number; end: number } | null,
  maxPoints: number,
) {
  const range = timeRange ? `${timeRange.start}:${timeRange.end}` : 'all'
  return `${curveKey}::${range}::${maxPoints}`
}

export const useSeriesStore = defineStore('series', () => {
  const registry = ref<Record<CurveKey, CurveRef>>({})
  const basket = ref<CompareBasketItem[]>([])
  const curveCache = ref<Record<string, CurveData>>({})
  const loadingKeys = ref<Record<string, boolean>>({})
  const queryWindow = ref<{ start: number; end: number } | null>(null)
  const maxPoints = ref(1600)
  const error = ref<string | null>(null)
  const refreshVersion = ref(0)

  const basketCurveKeys = computed(() => basket.value.map((item) => item.curveKey))

  function ensureCurveRef(selection: CurveSelection) {
    const key = createCurveKey(selection.sourceId, selection.batch, selection.column)
    const existing = registry.value[key]
    if (existing) {
      return existing
    }

    const curveRef: CurveRef = {
      key,
      sourceId: selection.sourceId,
      batch: selection.batch,
      column: selection.column,
      defaultLabel: buildCurveLabel(selection.sourceId, selection.batch, selection.column),
    }

    registry.value = {
      ...registry.value,
      [key]: curveRef,
    }

    return curveRef
  }

  function ensureCurveRefs(selections: CurveSelection[]) {
    return selections.map((selection) => ensureCurveRef(selection))
  }

  function addToBasket(selections: CurveSelection[]) {
    const keys = ensureCurveRefs(selections).map((curve) => curve.key)
    const existing = new Set(basket.value.map((item) => item.curveKey))
    const additions = keys
      .filter((curveKey) => !existing.has(curveKey))
      .map((curveKey) => ({ curveKey }))
    basket.value = [...basket.value, ...additions]
  }

  function removeFromBasket(curveKey: CurveKey) {
    basket.value = basket.value.filter((item) => item.curveKey !== curveKey)
  }

  function clearBasket() {
    basket.value = []
  }

  function setQueryWindow(window: { start: number; end: number } | null) {
    queryWindow.value = window
  }

  function setMaxPoints(value: number) {
    maxPoints.value = value
  }

  function getCurveData(curveKey: CurveKey) {
    return curveCache.value[createCacheKey(curveKey, queryWindow.value, maxPoints.value)] ?? null
  }

  async function ensureCurveData(curveKeys: CurveKey[]) {
    const curveRefs = curveKeys
      .map((curveKey) => registry.value[curveKey])
      .filter((curveRef): curveRef is CurveRef => Boolean(curveRef))

    const missing = curveRefs.filter((curveRef) => {
      const cacheKey = createCacheKey(curveRef.key, queryWindow.value, maxPoints.value)
      return !curveCache.value[cacheKey] && !pendingLoads.has(cacheKey)
    })

    const existingPending = curveRefs
      .map((curveRef) => createCacheKey(curveRef.key, queryWindow.value, maxPoints.value))
      .map((cacheKey) => pendingLoads.get(cacheKey))
      .filter((pending): pending is Promise<void> => Boolean(pending))

    if (missing.length === 0) {
      if (existingPending.length > 0) {
        await Promise.all(existingPending)
      }
      return curveRefs.map((curveRef) => getCurveData(curveRef.key)).filter(Boolean) as CurveData[]
    }

    const selections = missing.map((curveRef) => ({
      sourceId: curveRef.sourceId,
      batch: curveRef.batch,
      column: curveRef.column,
    }))

    for (const curveRef of missing) {
      loadingKeys.value[curveRef.key] = true
    }

    error.value = null
    const requestPromise = (async () => {
      const response = await querySeries({
        selections,
        timeRange: queryWindow.value ?? undefined,
        maxPoints: maxPoints.value,
      })

      const nextCache = { ...curveCache.value }
      for (const series of response.series) {
        const curveKey = createCurveKey(series.sourceId, series.batch, series.column)
        nextCache[createCacheKey(curveKey, queryWindow.value, maxPoints.value)] = {
          ...series,
          key: curveKey,
        }
      }
      curveCache.value = nextCache
    })()

    for (const curveRef of missing) {
      const cacheKey = createCacheKey(curveRef.key, queryWindow.value, maxPoints.value)
      pendingLoads.set(cacheKey, requestPromise)
    }

    try {
      await requestPromise
      if (existingPending.length > 0) {
        await Promise.all(existingPending)
      }
    } catch (cause) {
      error.value = cause instanceof Error ? cause.message : translate('errors.loadSeries')
      throw cause
    } finally {
      const nextLoading = { ...loadingKeys.value }
      for (const curveRef of missing) {
        const cacheKey = createCacheKey(curveRef.key, queryWindow.value, maxPoints.value)
        pendingLoads.delete(cacheKey)
        delete nextLoading[curveRef.key]
      }
      loadingKeys.value = nextLoading
    }

    return curveRefs.map((curveRef) => getCurveData(curveRef.key)).filter(Boolean) as CurveData[]
  }

  function hydrateWorkspace(snapshot: {
    basketCurveKeys?: CurveKey[]
    queryWindow?: { start: number; end: number } | null
    maxPoints?: number
    chartCurveKeys?: CurveKey[]
  }) {
    const persistedKeys = [...(snapshot.basketCurveKeys ?? []), ...(snapshot.chartCurveKeys ?? [])]

    for (const curveKey of persistedKeys) {
      const selection = selectionFromCurveKey(curveKey)
      if (selection) {
        ensureCurveRef(selection)
      }
    }

    basket.value = (snapshot.basketCurveKeys ?? []).map((curveKey) => ({ curveKey }))
    queryWindow.value = snapshot.queryWindow ?? null
    maxPoints.value = snapshot.maxPoints ?? 1600
  }

  function invalidateCache() {
    curveCache.value = {}
    refreshVersion.value++
  }

  return {
    registry,
    basket,
    curveCache,
    loadingKeys,
    queryWindow,
    maxPoints,
    error,
    refreshVersion,
    basketCurveKeys,
    ensureCurveRef,
    ensureCurveRefs,
    addToBasket,
    removeFromBasket,
    clearBasket,
    setQueryWindow,
    setMaxPoints,
    getCurveData,
    ensureCurveData,
    hydrateWorkspace,
    invalidateCache,
  }
})
