<script setup lang="ts">
import { onMounted, provide, watch } from 'vue'
import { documentContextKey } from '@/composables/documentContext'
import { useCatalogStore } from '@/stores/catalogStore'
import { useStudioStore } from '@/stores/studioStore'
import SourceLibraryPanel from './SourceLibraryPanel.vue'

const props = defineProps<{ documentId: string }>()
provide(documentContextKey, props.documentId)
const studio = useStudioStore()
const catalog = useCatalogStore(props.documentId)
onMounted(async () => {
  await catalog.loadCatalog()
  await activateSelectedSource()
})
watch(
  () => [studio.selectedSourceId, studio.selectedSourceDocumentId],
  () => {
    void activateSelectedSource()
  },
)
async function activateSelectedSource() {
  if (studio.selectedSourceDocumentId !== props.documentId) return
  const sourceId = studio.selectedSourceId
  if (sourceId && catalog.catalog.some((source) => source.id === sourceId))
    await catalog.setActiveSource(sourceId)
}
</script>

<template>
  <div class="source-adapter"><SourceLibraryPanel /></div>
</template>

<style scoped>
.source-adapter {
  border-top: 1px solid var(--border);
  min-height: 220px;
  max-height: 45%;
  overflow: auto;
}
</style>
