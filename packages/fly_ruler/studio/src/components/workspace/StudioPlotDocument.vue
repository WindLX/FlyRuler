<script setup lang="ts">
import { nextTick, onMounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import ChartCanvas from './ChartCanvas.vue'
import WorkspaceToolbar from './WorkspaceToolbar.vue'
import { usePlotView } from '@/composables/usePlotView'
import { useStudioStore } from '@/stores/studioStore'
import { useChartStore } from '@/stores/chartStore'
import { useCatalogStore } from '@/stores/catalogStore'
import { useSeriesStore } from '@/stores/seriesStore'
import { useArtifactStore } from '@/stores/artifactStore'

const props = defineProps<{ documentId: string }>()
const { t } = useI18n()
const emit = defineEmits<{ createPage: [view: import('@/types').PlotView] }>()
const studio = useStudioStore()
const { applyView, buildView } = usePlotView()
const chartStore = useChartStore()
const catalog = useCatalogStore()
const series = useSeriesStore()
const artifacts = useArtifactStore()
const error = ref('')
const missingSourceIds = ref<string[]>([])
const hydrated = ref(false)
const applyingView = ref(false)
const lastAppliedView = ref('')
async function applyDocumentView(view: import('@/types').PlotView, force = false) {
  const signature = JSON.stringify(view)
  if (!force && signature === lastAppliedView.value && missingSourceIds.value.length === 0) return
  applyingView.value = true
  try {
    const result = await applyView({ view, warnings: [] }, { allowMissingSources: true })
    missingSourceIds.value = result.missingSources
    lastAppliedView.value = signature
    hydrated.value = true
    error.value = ''
    await nextTick()
  } catch (cause) {
    error.value = cause instanceof Error ? cause.message : String(cause)
  } finally {
    applyingView.value = false
  }
}
onMounted(async () => {
  const document = studio.documents.find((item) => item.id === props.documentId)
  if (document?.kind !== 'plot') return
  await catalog.loadCatalog()
  await applyDocumentView(document.view)
})
watch(
  () => studio.catalogRevision,
  async () => {
    await catalog.loadCatalog()
    const catalogIds = new Set(catalog.catalog.map((source) => source.id))
    const changedIds = studio.changedSourceIds
    const presentIds = changedIds.filter((sourceId) => catalogIds.has(sourceId))
    const removedIds = changedIds.filter((sourceId) => !catalogIds.has(sourceId))
    for (const sourceId of removedIds) catalog.forgetSource(sourceId)
    await Promise.all(presentIds.map((sourceId) => catalog.reloadSource(sourceId)))
    series.invalidateCache(studio.changedSourceIds)
    artifacts.reset()
    await Promise.all(presentIds.map((sourceId) => artifacts.ensure(sourceId)))
    const document = studio.documents.find((item) => item.id === props.documentId)
    if (document?.kind === 'plot') await applyDocumentView(document.view, true)
  },
)
watch(
  () => studio.documents.find((item) => item.id === props.documentId),
  (document) => {
    if (document?.kind === 'plot' && hydrated.value) void applyDocumentView(document.view)
  },
  { deep: true },
)
watch(
  () => [chartStore.charts, chartStore.syncCharts],
  () => {
    if (!hydrated.value || applyingView.value) return
    const current = studio.documents.find((item) => item.id === props.documentId)
    if (current?.kind === 'plot') {
      const view = buildView()
      lastAppliedView.value = JSON.stringify(view)
      studio.updateDocument({ ...current, view, dirty: true })
    }
  },
  { deep: true },
)
</script>

<template>
  <section class="plot-document" data-testid="studio-plot" :data-document-id="documentId">
    <div class="plot-document-main">
      <p v-if="error" role="alert">{{ error }}</p>
      <p v-if="missingSourceIds.length" class="missing-sources" role="status">
        {{ t('studio.missingPlotSources', { sources: missingSourceIds.join(', ') }) }}
      </p>
      <WorkspaceToolbar /><ChartCanvas @create-page="emit('createPage', $event)" />
    </div>
  </section>
</template>

<style scoped>
.plot-document {
  height: 100%;
  overflow: hidden;
}
.plot-document-main {
  height: 100%;
  min-width: 0;
  overflow: hidden;
  display: flex;
  flex-direction: column;
}
.plot-document-main :deep(.plot-canvas) {
  min-width: 0;
  min-height: 0;
  flex: 1;
}
</style>
