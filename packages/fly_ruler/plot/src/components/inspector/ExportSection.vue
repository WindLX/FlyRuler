<script setup lang="ts">
/** 工作区菜单：快照操作与统一尺寸的 Python 导出表单。 */
import { computed, ref, useTemplateRef } from 'vue'
import { Download, FolderOutput, Upload, FileCode2 } from 'lucide-vue-next'
import { useI18n } from 'vue-i18n'
import { BaseButton } from '@ui'
import { exportPython, resolveView } from '@/api/client'
import { usePlotView } from '@/composables/usePlotView'
import { useSeriesStore } from '@/stores/seriesStore'
import { useUiStore } from '@/stores/uiStore'
const series = useSeriesStore()
const ui = useUiStore()
const { buildView, applyView } = usePlotView()
const { t } = useI18n()
const outputDir = ref('plot-export')
const includeData = ref(false)
const busy = ref(false)
const fileInput = useTemplateRef<HTMLInputElement>('snapshotInput')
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
function saveSnapshot() {
  const url = URL.createObjectURL(
    new Blob([JSON.stringify(buildView(), null, 2)], { type: 'application/json' }),
  )
  const link = document.createElement('a')
  link.href = url
  link.download = 'plot-view.json'
  link.click()
  URL.revokeObjectURL(url)
}
async function loadSnapshot(event: Event) {
  const input = event.target as HTMLInputElement
  const file = input.files?.[0]
  if (file)
    await perform(async () => {
      await applyView(await resolveView(JSON.parse(await file.text())))
    })
  input.value = ''
}
</script>
<template>
  <div class="workspace-menu">
    <div class="workspace-snapshot-actions">
      <button class="workspace-menu-item" :disabled="busy" @click="saveSnapshot">
        <Download :size="16" /><span>{{ t('script.saveSnapshot') }}</span>
      </button>
      <button class="workspace-menu-item" :disabled="busy" @click="fileInput?.click()">
        <Upload :size="16" /><span>{{ t('script.loadSnapshot') }}</span>
      </button>
      <input ref="snapshotInput" type="file" accept=".json" class="hidden" @change="loadSnapshot" />
    </div>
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
