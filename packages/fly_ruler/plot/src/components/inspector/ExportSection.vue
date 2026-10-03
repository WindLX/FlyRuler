<script setup lang="ts">
/**
 * 导出区：把当前视图导出为 Matplotlib Python 工程，并支持视图快照的保存与载入。
 */
import { computed, ref } from 'vue'
import { Download, FolderOutput, Upload } from 'lucide-vue-next'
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

const canExport = computed(() => !busy.value && outputDir.value.trim().length > 0)

/**
 * 执行一个可能失败的动作：统一设置忙碌状态并提示错误。
 *
 * @param action 需要执行的动作。
 */
async function perform(action: () => Promise<void>): Promise<void> {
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

/** 导出当前视图为 Python 工程。 */
async function exportView(): Promise<void> {
  await perform(async () => {
    const result = await exportPython(buildView(), outputDir.value, includeData.value)
    series.warnings = result.warnings
    ui.pushToast({
      title: t('export.exported'),
      description: result.outputDir,
      tone: 'success',
    })
  })
}

/** 把当前视图下载为 JSON 快照。 */
function saveSnapshot(): void {
  const url = URL.createObjectURL(
    new Blob([JSON.stringify(buildView(), null, 2)], { type: 'application/json' }),
  )
  const link = document.createElement('a')
  link.href = url
  link.download = 'plot-view.json'
  link.click()
  URL.revokeObjectURL(url)
}

/**
 * 从 JSON 快照恢复视图。
 *
 * @param event 文件输入事件。
 */
async function loadSnapshot(event: Event): Promise<void> {
  const input = event.target as HTMLInputElement
  const file = input.files?.[0]
  if (file) {
    await perform(async () => {
      const parsed: unknown = JSON.parse(await file.text())
      await applyView(await resolveView(parsed))
    })
  }
  input.value = ''
}
</script>

<template>
  <div class="space-y-2">
    <label class="block">
      <span class="tool-label">{{ t('export.outputDir') }}</span>
      <input
        v-model="outputDir"
        class="mono mt-0.5 h-6 w-full rounded border border-(--border-color) bg-(--card-bg) px-1.5 text-[11px] text-(--text-primary) outline-none placeholder:text-(--text-disabled) focus:border-(--accent)"
        :placeholder="t('export.outputDirPlaceholder')"
        :title="t('export.targetDir')"
      />
    </label>

    <label class="flex items-start gap-1.5 text-[11px] text-(--text-secondary)">
      <input v-model="includeData" type="checkbox" class="mt-0.5" />
      <span>
        {{ t('export.includeData') }}
        <span class="block text-[10px] text-(--text-muted)">{{ t('export.includeDataHint') }}</span>
      </span>
    </label>

    <BaseButton tone="primary" :disabled="!canExport" @click="exportView">
      <FolderOutput :size="12" />
      {{ t('export.exportPython') }}
    </BaseButton>

    <div class="flex flex-wrap items-center gap-2 border-t border-(--border-color) pt-2">
      <BaseButton size="xs" tone="ghost" :disabled="busy" @click="saveSnapshot">
        <Download :size="12" />
        {{ t('script.saveSnapshot') }}
      </BaseButton>
      <label
        class="flex cursor-pointer items-center gap-1 rounded border border-(--border-color) px-1.5 py-1 text-[11px] text-(--text-secondary) hover:border-(--border-strong)"
      >
        <Upload :size="12" />
        {{ t('script.loadSnapshot') }}
        <input type="file" accept=".json" class="hidden" :disabled="busy" @change="loadSnapshot" />
      </label>
    </div>
  </div>
</template>
