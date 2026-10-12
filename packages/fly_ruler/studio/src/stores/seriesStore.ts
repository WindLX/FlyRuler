/**
 * 曲线数据 store：登记轨迹与曲线引用、按「曲线 + 时间窗 + 降采样点数」缓存数据，
 * 并对并发请求做去重合并。
 */
import { defineStore } from 'pinia'
import { currentDocumentStoreId } from '@/composables/documentContext'
import { ref } from 'vue'

import { querySeries } from '@/api/client'
import { translate } from '@/i18n'
import {
  DEFAULT_MAX_POINTS,
  type PlotRun,
  type CurveData,
  type CurveKey,
  type CurveRef,
  type CurveSelection,
} from '@/types'
import {
  buildCurveLabel,
  createCurveKey,
  mergeRuns,
  selectionFromCurveKey,
} from '@/utils/workspace'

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
 * state：`registry` 曲线引用表、`runs` 轨迹、`curveCache` 数据缓存、`loadingKeys` 加载中曲线、
 * `queryWindow`/`maxPoints` 查询参数、`error`、`refreshVersion`（缓存失效计数）。
 */
export function useSeriesStore() {
  const documentId = currentDocumentStoreId()
  return defineStore(`series:${documentId}`, () => {
    const unavailable = ref<string[]>([])
    const registry = ref<Record<CurveKey, CurveRef>>({})
    const runs = ref<PlotRun[]>([])
    const missing = ref<'warn' | 'strict'>('warn')
    const warnings = ref<string[]>([])
    const scriptPath = ref('')
    const pendingLoads = new Map<string, Promise<void>>()
    const revisions = new Map<string, number>()
    const curveCache = ref<Record<string, CurveData>>({})
    const loadingKeys = ref<Record<string, boolean>>({})
    const queryWindow = ref<{ start: number; end: number } | null>(null)
    const maxPoints = ref(DEFAULT_MAX_POINTS)
    const error = ref<string | null>(null)
    const refreshVersion = ref(0)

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

    /**
     * 确保若干曲线选择都有对应轨迹（幂等，按数据源 + 批次去重）。
     *
     * 新交互允许直接点击变量加入图表，因此轨迹不再由面板逐条勾选维护；
     * 由本方法在加入曲线时补齐，保证快照与脚本上下文始终通过视图校验。
     */
    function ensureRuns(selections: CurveSelection[]) {
      if (selections.length === 0) return
      runs.value = mergeRuns(runs.value, selections)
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
      const window = queryWindow.value ? { ...queryWindow.value } : null
      const limit = maxPoints.value
      const revisionByKey = new Map(
        curveKeys.map((key) => [key, revisions.get(registry.value[key]?.sourceId ?? '') ?? 0]),
      )
      const requestKey = (ref: CurveRef) =>
        createCacheKey(ref.key, window, limit) + '::' + revisionByKey.get(ref.key)
      const curveRefs = curveKeys
        .map((curveKey) => registry.value[curveKey])
        .filter(
          (curveRef): curveRef is CurveRef =>
            Boolean(curveRef) && !unavailable.value.includes(curveRef!.key),
        )

      const missing = curveRefs.filter((curveRef) => {
        const cacheKey = requestKey(curveRef)
        return !getCurveData(curveRef.key) && !pendingLoads.has(cacheKey)
      })

      const existingPending = curveRefs
        .map((curveRef) => requestKey(curveRef))
        .map((cacheKey) => pendingLoads.get(cacheKey))
        .filter((pending): pending is Promise<void> => Boolean(pending))

      if (missing.length === 0) {
        if (existingPending.length > 0) {
          await Promise.all(existingPending)
        }
        return curveRefs
          .map((curveRef) => getCurveData(curveRef.key))
          .filter(Boolean) as CurveData[]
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
          timeRange: window ?? undefined,
          maxPoints: limit,
        })

        const nextCache = { ...curveCache.value }
        for (const series of response.series) {
          const curveKey = createCurveKey(series.sourceId, series.batch, series.column)
          if ((revisions.get(series.sourceId) ?? 0) !== revisionByKey.get(curveKey)) continue
          nextCache[createCacheKey(curveKey, window, limit)] = {
            ...series,
            key: curveKey,
          }
        }
        curveCache.value = nextCache
      })()

      for (const curveRef of missing) {
        const cacheKey = requestKey(curveRef)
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
          const cacheKey = requestKey(curveRef)
          pendingLoads.delete(cacheKey)
          delete nextLoading[curveRef.key]
        }
        loadingKeys.value = nextLoading
      }

      return curveRefs.map((curveRef) => getCurveData(curveRef.key)).filter(Boolean) as CurveData[]
    }

    /** Restore curve references from a validated complete view. */
    function hydrateWorkspace(snapshot: {
      runs: PlotRun[]
      maxPoints: number
      chartCurveKeys: CurveKey[]
    }) {
      invalidateCache()
      registry.value = {}
      unavailable.value = []
      runs.value = snapshot.runs
      for (const key of snapshot.chartCurveKeys) {
        const selection = selectionFromCurveKey(key)
        if (selection) ensureCurveRef(selection)
      }
      queryWindow.value = null
      maxPoints.value = snapshot.maxPoints
      invalidateCache()
    }

    /** Invalidate every window for changed sources; late responses retain the old revision. */
    function invalidateCache(
      sourceIds = [...new Set(Object.values(registry.value).map((ref) => ref.sourceId))],
    ) {
      for (const sourceId of sourceIds) revisions.set(sourceId, (revisions.get(sourceId) ?? 0) + 1)
      curveCache.value = Object.fromEntries(
        Object.entries(curveCache.value).filter(([, data]) => !sourceIds.includes(data.sourceId)),
      )
      refreshVersion.value++
    }

    return {
      registry,
      unavailable,
      runs,
      missing,
      warnings,
      scriptPath,
      curveCache,
      loadingKeys,
      queryWindow,
      maxPoints,
      error,
      refreshVersion,
      ensureCurveRef,
      ensureCurveRefs,
      ensureRuns,
      setQueryWindow,
      setMaxPoints,
      getCurveData,
      ensureCurveData,
      hydrateWorkspace,
      invalidateCache,
    }
  })()
}
