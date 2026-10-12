<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import BreadcrumbNav from '@/modelgraph/components/panels/BreadcrumbNav.vue'
import FlowCanvas from '@/modelgraph/components/graph/FlowCanvas.vue'
import SystemOverviewPanel from '@/modelgraph/components/panels/SystemOverviewPanel.vue'
import { useSystemStore } from '@/modelgraph/stores/systemStore'
import { useStudioStore } from '@/stores/studioStore'
import type { ModelSnapshot } from '@/types/studio'

const props = defineProps<{ documentId: string }>()
const studio = useStudioStore()
const graph = useSystemStore()
const document = computed(() => studio.documents.find((item) => item.id === props.documentId))
const resourceId = computed(() =>
  document.value?.kind === 'model' ? document.value.resourceId : '',
)
const snapshot = ref<ModelSnapshot | null>(null)
const graphReady = ref(false)
const modelError = ref('')
onMounted(async () => {
  if (document.value?.kind !== 'model') return
  try {
    snapshot.value = await graph.loadSystem(document.value.resourceId)
    if (document.value.identity && document.value.identity !== snapshot.value.identity)
      throw new Error('The model identity no longer matches this document.')
    graph.pathStack = [...document.value.pathStack]
    if (document.value.selectedNodeId) graph.selectNode(document.value.selectedNodeId)
    if (document.value.selectedPortPath) {
      if (!graph.locatePort(document.value.selectedPortPath))
        throw new Error(`Port not found in model: ${document.value.selectedPortPath}`)
    }
    if (!document.value.identity)
      studio.updateDocument({ ...document.value, identity: snapshot.value.identity })
    graphReady.value = true
  } catch (cause) {
    modelError.value = cause instanceof Error ? cause.message : String(cause)
  }
})
watch(
  () => graph.pathStack,
  (pathStack) => {
    if (
      document.value?.kind === 'model' &&
      JSON.stringify(document.value.pathStack) !== JSON.stringify(pathStack)
    )
      studio.updateDocument({ ...document.value, pathStack: [...pathStack] })
  },
  { deep: true },
)
watch(
  () => graph.selectedNodeId,
  (selectedNodeId) => {
    if (document.value?.kind === 'model' && selectedNodeId)
      studio.updateDocument({ ...document.value, selectedNodeId })
  },
)
watch(
  () => (document.value?.kind === 'model' ? document.value.selectedPortPath : undefined),
  (portPath) => {
    if (!graphReady.value || !portPath) return
    graph.locatePort(portPath)
  },
)
watch(
  () => graph.selectedPortPath,
  (selectedPortPath) => {
    if (document.value?.kind === 'model' && document.value.selectedPortPath !== selectedPortPath)
      studio.updateDocument({ ...document.value, selectedPortPath: selectedPortPath ?? undefined })
  },
)
function viewportChanged(viewport: { x: number; y: number; zoom: number }) {
  if (
    document.value?.kind === 'model' &&
    JSON.stringify(document.value.viewport) !== JSON.stringify(viewport)
  )
    studio.updateDocument({ ...document.value, viewport })
}
</script>

<template>
  <section
    class="model-document"
    data-testid="studio-document"
    :data-document-id="documentId"
    :data-model-resource-id="resourceId"
  >
    <p v-if="modelError" role="alert" class="model-error">{{ modelError }}</p>
    <header>
      <div>
        <strong>{{ document?.title }}</strong
        ><span v-if="snapshot"> · {{ snapshot.identity }}</span>
      </div>
      <BreadcrumbNav />
    </header>
    <div class="model-content">
      <SystemOverviewPanel class="model-overview" /><FlowCanvas
        class="model-flow"
        :initial-viewport="document?.kind === 'model' ? document.viewport : undefined"
        @viewport-change="viewportChanged"
      />
    </div>
  </section>
</template>

<style scoped>
.model-document {
  height: 100%;
  display: flex;
  flex-direction: column;
  overflow: hidden;
}
.model-document > header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  min-height: 44px;
  padding: 5px 10px;
  border-bottom: 1px solid var(--border);
}
.model-document > header > div {
  white-space: nowrap;
}
.model-content {
  display: flex;
  min-height: 0;
  flex: 1;
  overflow: hidden;
}
.model-overview {
  width: 250px;
  flex: none;
  border-right: 1px solid var(--border);
  overflow: auto;
}
.model-flow {
  min-width: 0;
  flex: 1;
}
.model-error {
  padding: 8px;
  color: var(--danger);
}
</style>
