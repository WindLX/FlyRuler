<script setup lang="ts">
/** 选中绘图页的 Python 导出表单。 */
import { computed, ref } from 'vue'
import { FolderOutput, FileCode2 } from 'lucide-vue-next'
import { useI18n } from 'vue-i18n'
import { BaseButton } from '@ui'
import { exportPython } from '@/api/client'
import { usePlotView } from '@/composables/usePlotView'
import { useSeriesStore } from '@/stores/seriesStore'
import { useUiStore } from '@/stores/uiStore'
const series = useSeriesStore()
const ui = useUiStore()
const { buildView } = usePlotView()
const { t } = useI18n()
const outputDir = ref('plot-export')
const includeData = ref(false)
const busy = ref(false)
const canExport = computed(() => !busy.value && outputDir.value.trim().length > 0)
async function perform(action: () => Promise<void>) {
  busy.value = true
  try {
    await action()
  } catch (cause) {
    const message = cause instanceof Error ? cause.message : String(cause)
    series.warnings = [message]
    ui.pushToast({ title: t('export.exportFailed'), description: message, tone: 'danger' })
  } finally {
    busy.value = false
  }
}
async function exportView() {
  await perform(async () => {
    const result = await exportPython(buildView(), outputDir.value, includeData.value)
    series.warnings = result.warnings
    ui.pushToast({ title: t('export.exported'), description: result.outputDir, tone: 'success' })
  })
}
</script>
<template>
  <div class="workspace-menu">
    <section class="workspace-export-form">
      <header>
        <FileCode2 :size="16" /><strong>{{ t('export.exportPython') }}</strong>
      </header>
      <label class="inspector-field"
        ><span>{{ t('export.outputDir') }}</span
        ><input v-model="outputDir" :disabled="busy"
      /></label>
      <label class="workspace-data-toggle"
        ><input v-model="includeData" type="checkbox" :disabled="busy" /><span>{{
          t('export.includeData')
        }}</span></label
      >
      <BaseButton size="sm" tone="primary" block :disabled="!canExport" @click="exportView"
        ><FolderOutput :size="16" />{{ t('export.exportPython') }}</BaseButton
      >
    </section>
  </div>
</template>
