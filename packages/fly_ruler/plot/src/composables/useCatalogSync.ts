/** Serialize refreshes; invalidate source revisions before reloading structures. */
import { onBeforeUnmount, ref } from 'vue'
import { useCatalogStore } from '@/stores/catalogStore'
import { useSeriesStore } from '@/stores/seriesStore'
import { useUiStore } from '@/stores/uiStore'
import { useScriptStore } from '@/stores/scriptStore'
import { useArtifactStore } from '@/stores/artifactStore'
import { translate } from '@/i18n'

export function useCatalogSync() {
  const catalog = useCatalogStore()
  const series = useSeriesStore()
  const ui = useUiStore()
  const connected = ref(false)
  let source: EventSource | undefined
  let timer: ReturnType<typeof setTimeout> | undefined
  let delay = 1000
  let queue = Promise.resolve()
  let closed = false
  async function refresh(paths: string[]) {
    const oldIds = new Set(catalog.catalog.map((source) => source.id))
    await catalog.loadCatalog()
    for (const id of paths) {
      if (!catalog.catalog.some((source) => source.id === id))
        series.warnings = [...new Set([...series.warnings, `${translate('plot.deleted')}: ${id}`])]
      if (catalog.loadedSources[id]) await catalog.reloadSource(id)
    }
    const artifacts = useArtifactStore()
    const relevant = new Set([
      catalog.activeSourceId,
      ...Object.values(series.registry).map((ref) => ref.sourceId),
    ])
    await Promise.all(
      paths
        .filter((id) => relevant.has(id) && catalog.catalog.some((source) => source.id === id))
        .map((id) => artifacts.ensure(id)),
    )
    series.unavailable = Object.values(series.registry)
      .filter((ref) => {
        const structure = catalog.loadedSources[ref.sourceId]?.structure
        return (
          !structure ||
          !structure.batches.includes(ref.batch) ||
          !structure.columns.includes(ref.column)
        )
      })
      .map((ref) => ref.key)
    if (series.unavailable.length)
      series.warnings = [
        ...new Set([
          ...series.warnings,
          ...series.unavailable.map((key) => `Missing curve: ${key}`),
        ]),
      ]
    series.refreshVersion++
    const added = catalog.catalog.filter((source) => !oldIds.has(source.id))
    ui.pushToast({
      title: translate('plot.catalogUpdated'),
      description: added.length ? added.map((source) => source.id).join('\n') : paths.join('\n'),
      tone: 'info',
    })
  }
  function report(error: unknown) {
    series.warnings = [...series.warnings, error instanceof Error ? error.message : String(error)]
  }
  function connect() {
    source = new EventSource('/api/events')
    source.onopen = () => {
      connected.value = true
      delay = 1000
      void useScriptStore().refresh()
    }
    source.onmessage = (event) => {
      const payload = JSON.parse(event.data) as { type: string; sources?: string[] }
      if (payload.type === 'scriptChanged') {
        const scripts = useScriptStore()
        void scripts.refresh()
        return
      }
      if (payload.type !== 'catalogChanged') return
      useArtifactStore().reset()
      const paths = payload.sources?.length ? payload.sources : Object.keys(catalog.loadedSources)
      series.unavailable = [
        ...new Set([
          ...series.unavailable,
          ...Object.values(series.registry)
            .filter((ref) => paths.includes(ref.sourceId))
            .map((ref) => ref.key),
        ]),
      ]
      series.invalidateCache(paths)
      queue = queue.then(() => refresh(paths)).catch(report)
    }
    source.onerror = () => {
      connected.value = false
      source?.close()
      if (closed) return
      timer = setTimeout(() => {
        connect()
        series.invalidateCache()
        queue = queue.then(() => refresh(Object.keys(catalog.loadedSources))).catch(report)
      }, delay)
      delay = Math.min(delay * 2, 30000)
    }
  }
  connect()
  onBeforeUnmount(() => {
    closed = true
    clearTimeout(timer)
    source?.close()
  })
  return { connected }
}
