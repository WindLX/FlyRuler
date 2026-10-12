<script setup lang="ts">
import { computed, provide } from 'vue'
import { useStudioStore } from '@/stores/studioStore'
import { documentContextKey } from '@/composables/documentContext'
import { useI18n } from 'vue-i18n'
import ChartInspectorDrawer from './ChartInspectorDrawer.vue'
import InspectorPanel from '@/modelgraph/components/panels/InspectorPanel.vue'

const props = defineProps<{ documentId: string | null }>()
provide(documentContextKey, props.documentId ?? 'studio:default')
const studio = useStudioStore()
const { t } = useI18n()
const active = computed(
  () => studio.documents.find((document) => document.id === props.documentId) ?? null,
)
function locateModelPort(target: { resourceId: string; identity: string; portPath: string }) {
  studio.locateModelPort(target)
}
</script>

<template>
  <aside class="active-inspector">
    <ChartInspectorDrawer v-if="active?.kind === 'plot'" @locate-model-port="locateModelPort" />
    <InspectorPanel v-else-if="active?.kind === 'model'" />
    <div v-else-if="active?.kind === 'script'" class="inspector-empty">
      {{ t('studio.scriptDocument') }}
    </div>
    <div v-else class="inspector-empty">{{ t('studio.selectDocument') }}</div>
  </aside>
</template>

<style scoped>
.active-inspector {
  min-width: 0;
  overflow: auto;
  border-left: 1px solid var(--border);
  background: var(--panel-bg);
}
.inspector-empty {
  padding: 14px;
  color: var(--text-muted);
  font-size: 12px;
}
</style>
