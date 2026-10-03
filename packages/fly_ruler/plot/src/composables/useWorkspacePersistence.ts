/** Save only the shared view; legacy snapshots never enter the new format. */
import { onBeforeUnmount, watch } from 'vue'
import { getWorkspace, saveWorkspace, getStartupScript } from '@/api/client'
import { usePlotView } from './usePlotView'
import { useUiStore } from '@/stores/uiStore'
import { useSeriesStore } from '@/stores/seriesStore'
import { translate } from '@/i18n'

export function useWorkspacePersistence() {
  const { buildView, applyView } = usePlotView()
  const ui = useUiStore()
  const series = useSeriesStore()
  let timer: ReturnType<typeof setTimeout> | undefined
  let hydrated = false
  async function hydrate() {
    try {
      try {
        const loaded = await getWorkspace()
        series.warnings = loaded.warnings
        if (loaded.view) await applyView({ view: loaded.view, warnings: loaded.warnings })
      } catch (error) {
        series.warnings = [error instanceof Error ? error.message : String(error)]
      }
      const startup = await getStartupScript()
      if (startup.result) await applyView(startup.result)
      if (startup.path) series.scriptPath = startup.path
      if (startup.error) series.warnings = [...series.warnings, startup.error]
    } finally {
      hydrated = true
    }
  }
  watch(
    buildView,
    () => {
      if (!hydrated) return
      clearTimeout(timer)
      timer = setTimeout(async () => {
        try {
          await saveWorkspace(buildView())
        } catch (error) {
          ui.pushToast({
            title: translate('plot.saveFailed'),
            description: error instanceof Error ? error.message : String(error),
            tone: 'danger',
          })
        }
      }, 180)
    },
    { deep: true },
  )
  onBeforeUnmount(() => clearTimeout(timer))
  return { hydrate }
}
