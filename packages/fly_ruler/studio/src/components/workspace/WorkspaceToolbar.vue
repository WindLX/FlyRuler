<script setup lang="ts">
import { onBeforeUnmount, onMounted, shallowRef, useTemplateRef } from 'vue'
import { useI18n } from 'vue-i18n'
import { Plus, FolderOpen, ChevronDown } from 'lucide-vue-next'
import { BaseButton } from '@ui'
import { useChartStore } from '@/stores/chartStore'
import ExportSection from '../inspector/ExportSection.vue'
const charts = useChartStore()
const open = shallowRef(false)
const anchor = useTemplateRef<HTMLElement>('anchor')
const { t } = useI18n()
function dismiss(event: PointerEvent) {
  if (event.target instanceof Node && !anchor.value?.contains(event.target)) open.value = false
}
function escape(event: KeyboardEvent) {
  if (event.key === 'Escape') open.value = false
}
onMounted(() => {
  document.addEventListener('pointerdown', dismiss)
  document.addEventListener('keydown', escape)
})
onBeforeUnmount(() => {
  document.removeEventListener('pointerdown', dismiss)
  document.removeEventListener('keydown', escape)
})
</script>
<template>
  <div class="plot-page-toolbar flex items-center gap-2">
    <BaseButton size="sm" tone="primary" @click="charts.addChart()"
      ><Plus :size="15" />{{ t('common.createChart') }}</BaseButton
    >
    <div ref="anchor" class="workspace-menu-anchor">
      <BaseButton size="sm" :aria-expanded="open" @click="open = !open"
        ><FolderOpen :size="15" />{{ t('workbench.workspace')
        }}<ChevronDown :size="13" :class="{ 'rotate-180': open }"
      /></BaseButton>
      <div v-show="open" class="workspace-popover" :aria-label="t('workbench.workspace')">
        <ExportSection />
      </div>
    </div>
  </div>
</template>

<style scoped>
.plot-page-toolbar {
  position: relative;
  z-index: 60;
  flex: none;
  padding: 4px 8px;
}
.workspace-popover {
  left: 0;
  right: auto;
}
</style>
