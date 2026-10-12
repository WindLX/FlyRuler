<script setup lang="ts">
import { computed } from 'vue'
import type { DockviewApi, DockviewPanelApi } from 'dockview-vue'
import { useStudioStore } from '@/stores/studioStore'
import { useI18n } from 'vue-i18n'
import { confirmAndCloseScriptDocument } from '@/composables/scriptModelDrafts'

const props = defineProps<{
  params: { api: DockviewPanelApi; params: { documentId: string }; containerApi: DockviewApi }
}>()
const studio = useStudioStore()
const { t } = useI18n()
const sourceTooltip = computed(() => {
  const document = studio.documents.find((item) => item.id === props.params.params.documentId)
  return document?.kind === 'model' || document?.kind === 'script'
    ? (studio.resources.find((resource) => resource.id === document.resourceId)?.path ??
        props.params.api.title)
    : props.params.api.title
})
function close() {
  const { api, params } = props.params
  confirmAndCloseScriptDocument(
    () => studio.confirmClose(params.documentId),
    () => studio.discardScriptDrafts(params.documentId),
    () => api.close(),
  )
}
</script>

<template>
  <div class="studio-tab">
    <span :title="sourceTooltip">{{ params.api.title }}</span
    ><button :aria-label="t('common.close')" :title="t('common.close')" @click.stop="close">
      ×
    </button>
  </div>
</template>

<style scoped>
.studio-tab {
  height: 100%;
  display: flex;
  align-items: center;
  gap: 8px;
}
.studio-tab span {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.studio-tab button {
  width: 18px;
  height: 18px;
  border: 0;
  border-radius: 3px;
  background: transparent;
  color: inherit;
  cursor: pointer;
}
.studio-tab button:hover {
  background: var(--border);
}
</style>
