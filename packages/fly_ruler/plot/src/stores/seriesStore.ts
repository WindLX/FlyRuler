/**
 * 曲线数据 store：登记曲线引用、维护对比篮、按「曲线 + 时间窗 + 降采样点数」缓存数据，
 * 并对并发请求做去重合并。
 */
import { defineStore } from 'pinia'
import { computed, ref } from 'vue'

import { querySeries } from '@/api/client'
import { translate } from '@/i18n'
import {
  DEFAULT_MAX_POINTS,
  type CompareBasketItem,
  type CurveData,
  type CurveKey,
  type CurveRef,
  type CurveSelection,
} from '@/types'
import { buildCurveLabel, createCurveKey, selectionFromCurveKey } from '@/utils/workspace'

/**
 * 正在进行的请求，按缓存键去重：多个调用方共享同一个 `Promise`。
 *
 * 放在 store 之外是为了在 Pinia 实例重建后仍能复用飞行中的请求。
 */
const pendingLoads = new Map<string, Promise<void>>()

/**
 * 生成曲线数据的缓存键。
 *
 * @param curveKey 曲线唯一键。
 * @param timeRange 时间窗口，`null` 表示全时段（记为 `all`）。
 * @param maxPoints 降采样上限。
 * @returns 形如 `curveKey::start:end::maxPoints` 的键。
 */
function createCacheKey(
  curveKey: string,
  timeRange: { start: number; end: number } | null,
  maxPoints: number,
) {
  const range = timeRange ? `${timeRange.start}:${timeRange.end}` : 'all'
  return `${curveKey}::${range}::${maxPoints}`
}

/**
 * 曲线数据状态容器（Pinia setup store）。
 *
 * state：`registry` 曲线引用表、`basket` 对比篮、`curveCache` 数据缓存、`loadingKeys` 加载中曲线、
 * `queryWindow`/`maxPoints` 查询参数、`error`、`refreshVersion`（缓存失效计数）。
 * getters：`basketCurveKeys`。
 */
export const useSeriesStore = defineStore('series', () => {
  const registry = ref<Record<CurveKey, CurveRef>>({})
  const basket = ref<CompareBasketItem[]>([])
  const curveCache = ref<Record<string, CurveData>>({})
  const loadingKeys = ref<Record<string, boolean>>({})
  const queryWindow = ref<{ start: number; end: number } | null>(null)
  const maxPoints = ref(DEFAULT_MAX_POINTS)
  const error = ref<string | null>(null)
  const refreshVersion = ref(0)

  const basketCurveKeys = computed(() => basket.value.map((item) => item.curveKey))

  /**
   * 登记曲线引用（幂等），已存在时直接返回旧对象。
   *
   * @param selection 数据源 + 批次 + 列名。
   * @returns 该曲线的 `CurveRef`。
   */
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

  /** 批量登记曲线引用。 */
  function ensureCurveRefs(selections: CurveSelection[]) {
    return selections.map((selection) => ensureCurveRef(selection))
  }

  /** 把曲线加入对比篮，已存在的曲线键会被跳过。 */
  function addToBasket(selections: CurveSelection[]) {
    const keys = ensureCurveRefs(selections).map((curve) => curve.key)
    const existing = new Set(basket.value.map((item) => item.curveKey))
    const additions = keys
      .filter((curveKey) => !existing.has(curveKey))
      .map((curveKey) => ({ curveKey }))
    basket.value = [...basket.value, ...additions]
  }

  /** 从对比篮移除一条曲线（不清理 `registry`）。 */
  function removeFromBasket(curveKey: CurveKey) {
    basket.value = basket.value.filter((item) => item.curveKey !== curveKey)
  }

  /** 清空对比篮。 */
  function clearBasket() {
    basket.value = []
  }

  /** 设置查询时间窗；`null` 表示查询全时段。 */
  function setQueryWindow(window: { start: number; end: number } | null) {
    queryWindow.value = window
  }

  /** 设置降采样点数上限（会进入缓存键，因此改变后会重新请求）。 */
  function setMaxPoints(value: number) {
    maxPoints.value = value
  }

  /**
   * 按当前时间窗与降采样值取缓存数据。
   *
   * @returns 命中时返回 `CurveData`，否则为 `null`。
   */
  function getCurveData(curveKey: CurveKey) {
    return curveCache.value[createCacheKey(curveKey, queryWindow.value, maxPoints.value)] ?? null
  }

  /**
   * 确保若干曲线已加载：未登记的曲线被忽略，缺失的数据合并成一次请求，
   * 并复用 `pendingLoads` 中相同缓存键的请求。
   *
   * @param curveKeys 目标曲线键。
   * @returns 已就绪的曲线数据；仍未取到的曲线不会出现在结果中。
   * @throws 请求失败时透传错误并写入 `error`。
   */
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

  /**
   * 从工作区快照恢复：先按保存的曲线键重建 `registry`，再恢复对比篮、时间窗与降采样值。
   */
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
    maxPoints.value = snapshot.maxPoints ?? DEFAULT_MAX_POINTS
  }

  /** 清空数据缓存并递增 `refreshVersion`，促使图表重新取数。 */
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
