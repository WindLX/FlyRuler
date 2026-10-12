/**
 * 编译产物 store：按数据源缓存「记录 → 产物 → 端口」的解析结果与列到端口的匹配表。
 *
 * 界面上的三态（精确 / 推断 / 未关联）全部来自这里，任何一处展示都必须经过同一份数据，
 * 避免数据源卡与检查器给出不一致的结论。
 */
import { defineStore } from 'pinia'
import { currentDocumentStoreId } from '@/composables/documentContext'
import { ref } from 'vue'

import { getArtifactPorts, resolveArtifact } from '@/api/client'
import { translate } from '@/i18n'
import type { ArtifactPort, ArtifactResolution, ArtifactStatus, ColumnPortMatch } from '@/types'

/**
 * 数据源产物关联的界面状态：`idle` 未请求、`loading` 请求中、`error` 请求失败，
 * 其余取值直接来自解析结果。
 */
export type ArtifactUiStatus = 'idle' | 'loading' | 'exact' | 'unlinked' | 'error'

/**
 * 产物与端口的状态容器（Pinia setup store）。
 *
 * state：`resolutions` 解析结果、`portsBySource` 端口清单、`matchesBySource` 列匹配表、
 * `pendingBySource` 请求中标记与 `errorBySource` 错误消息。
 */
export function useArtifactStore() {
  const documentId = currentDocumentStoreId()
  return defineStore(`artifact:${documentId}`, () => {
    let generation = 0
    const resolutions = ref<Record<string, ArtifactResolution | undefined>>({})
    const portsBySource = ref<Record<string, ArtifactPort[]>>({})
    const matchesBySource = ref<Record<string, Record<string, ColumnPortMatch>>>({})
    const pendingBySource = ref<Record<string, boolean>>({})
    const errorBySource = ref<Record<string, string | undefined>>({})

    /**
     * 取某个数据源的界面状态。
     *
     * @param sourceId 数据源 id。
     * @returns 界面状态；从未请求过时返回 `idle`。
     */
    function statusFor(sourceId: string): ArtifactUiStatus {
      if (pendingBySource.value[sourceId]) {
        return 'loading'
      }
      if (errorBySource.value[sourceId]) {
        return 'error'
      }
      const status = resolutions.value[sourceId]?.status
      return status === 'exact' ? 'exact' : status ? 'unlinked' : 'idle'
    }

    /**
     * 取某列到模型端口的关联状态。
     *
     * @param sourceId 数据源 id。
     * @param column 完整列名。
     * @returns `exact`/`inferred`/`unlinked`；产物未解析时返回 `unlinked`。
     */
    function confidenceFor(sourceId: string, column: string): ArtifactStatus {
      const match = matchesBySource.value[sourceId]?.[column]
      return match?.confidence === 'exact' ? 'exact' : 'unlinked'
    }

    /**
     * 取某列匹配到的端口。
     *
     * @param sourceId 数据源 id。
     * @param column 完整列名。
     * @returns 匹配到的端口；未命中或未解析时缺省。
     */
    function portFor(sourceId: string, column: string): ArtifactPort | undefined {
      const match = matchesBySource.value[sourceId]?.[column]
      const path = match?.confidence === 'exact' ? match.portPath : undefined
      if (!path) {
        return undefined
      }
      return (portsBySource.value[sourceId] ?? []).find((port) => port.path === path)
    }

    /**
     * 取某列匹配到的端口路径。
     *
     * @param sourceId 数据源 id。
     * @param column 完整列名。
     * @returns 匹配到的端口路径；未命中时缺省。
     */
    function portPathFor(sourceId: string, column: string): string | undefined {
      const match = matchesBySource.value[sourceId]?.[column]
      return match?.confidence === 'exact' ? match.portPath : undefined
    }

    /**
     * 取某个数据源的全部端口。
     *
     * @param sourceId 数据源 id。
     * @returns 端口列表；未解析时为空数组。
     */
    function portsOf(sourceId: string): ArtifactPort[] {
      return portsBySource.value[sourceId] ?? []
    }

    /**
     * 取某个数据源的解析告警（例如校验和不匹配）。
     *
     * @param sourceId 数据源 id。
     * @returns 告警文本列表。
     */
    function warningsFor(sourceId: string): string[] {
      return resolutions.value[sourceId]?.warnings ?? []
    }

    /**
     * 取某个数据源的请求错误消息。
     *
     * @param sourceId 数据源 id。
     * @returns 错误消息；无错误时缺省。
     */
    function errorFor(sourceId: string): string | undefined {
      return errorBySource.value[sourceId]
    }

    /**
     * 按需解析数据源的编译产物并缓存结果；已解析成功且未强制刷新时直接返回。
     *
     * 解析步骤：先解析产物根与 manifest，再拉取端口清单与列匹配表。任一步失败都记录错误，
     * 不抛出异常，界面据此显示「未关联模型」而不是崩溃。
     *
     * @param sourceId 数据源 id。
     * @param options `force` 为 true 时忽略缓存重新解析。
     */
    async function ensure(sourceId: string, options: { force?: boolean } = {}): Promise<void> {
      if (pendingBySource.value[sourceId]) {
        return
      }
      if (!options.force && resolutions.value[sourceId]) {
        return
      }

      const captured = generation
      pendingBySource.value = { ...pendingBySource.value, [sourceId]: true }
      errorBySource.value = { ...errorBySource.value, [sourceId]: undefined }
      try {
        const resolution = await resolveArtifact(sourceId)
        const payload =
          resolution.status === 'unlinked'
            ? { ports: [], columns: {} }
            : await getArtifactPorts(sourceId)
        if (captured !== generation) return
        resolutions.value = { ...resolutions.value, [sourceId]: resolution }
        portsBySource.value = { ...portsBySource.value, [sourceId]: payload.ports }
        matchesBySource.value = { ...matchesBySource.value, [sourceId]: payload.columns }
      } catch (cause) {
        if (captured !== generation) return
        errorBySource.value = {
          ...errorBySource.value,
          [sourceId]: cause instanceof Error ? cause.message : translate('errors.loadArtifact'),
        }
      } finally {
        if (captured === generation)
          pendingBySource.value = { ...pendingBySource.value, [sourceId]: false }
      }
    }

    /**
     * 清空全部解析缓存，用于数据目录刷新后重新解析。
     *
     * 产物根覆盖属于视图内容而非缓存，因此不在这里清空。
     */
    function reset(): void {
      generation++
      resolutions.value = {}
      portsBySource.value = {}
      matchesBySource.value = {}
      pendingBySource.value = {}
      errorBySource.value = {}
    }

    return {
      resolutions,
      portsBySource,
      matchesBySource,
      pendingBySource,
      errorBySource,
      statusFor,
      confidenceFor,
      portFor,
      portPathFor,
      portsOf,
      warningsFor,
      errorFor,
      ensure,
      reset,
    }
  })()
}
