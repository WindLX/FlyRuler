<script setup lang="ts">
/**
 * 脚本区：编辑本地 TS 脚本路径、运行脚本并查看结构化结果。
 *
 * 服务端在超时或非零退出时仍返回 200，因此这里把退出码、耗时、超时标记
 * 与子进程的 stdout/stderr 一并呈现，失败原因不再只出现在服务端日志里。
 */
import { computed, onMounted, ref } from 'vue'
import { Download, FileCode2, Play } from 'lucide-vue-next'
import { useI18n } from 'vue-i18n'

import { BaseButton } from '@ui'

import { getStartupScript, runScript, type ScriptRunOutcome } from '@/api/client'
import { usePlotView } from '@/composables/usePlotView'
import { useSeriesStore } from '@/stores/seriesStore'
import { useUiStore } from '@/stores/uiStore'

/** 默认脚本超时（毫秒），与服务端默认值一致。 */
const DEFAULT_TIMEOUT_MS = 60_000

const series = useSeriesStore()
const ui = useUiStore()
const { applyView } = usePlotView()
const { t } = useI18n()

const busy = ref(false)
const timeoutSeconds = ref(DEFAULT_TIMEOUT_MS / 1000)
const outcome = ref<ScriptRunOutcome | null>(null)

const timeoutHint = computed(() =>
  t('script.timeoutHint', { seconds: timeoutSeconds.value || DEFAULT_TIMEOUT_MS / 1000 }),
)
const durationText = computed(() =>
  outcome.value?.durationMs === undefined ? '' : `${outcome.value.durationMs} ms`,
)

onMounted(async () => {
  try {
    const startup = await getStartupScript()
    if (startup.path) {
      series.scriptPath = startup.path
    }
  } catch (cause) {
    series.warnings = [cause instanceof Error ? cause.message : String(cause)]
  }
})

/**
 * 运行脚本：把服务端返回的结果应用到视图，并保留 stdout/stderr 供审阅。
 */
async function run(): Promise<void> {
  if (!series.scriptPath) {
    ui.pushToast({ title: t('script.missingPath'), tone: 'warning' })
    return
  }

  busy.value = true
  outcome.value = null
  try {
    const result = await runScript(series.scriptPath, timeoutSeconds.value * 1000)
    outcome.value = result
    if (result.result) {
      await applyView(result.result)
    }
    if (result.timeout) {
      ui.pushToast({
        title: t('script.timeoutTitle'),
        description: t('script.timeoutDescription', { seconds: timeoutSeconds.value }),
        tone: 'danger',
      })
    } else if (typeof result.exitCode === 'number' && result.exitCode !== 0) {
      ui.pushToast({
        title: t('script.runFailed'),
        description: result.stderr?.trim() || undefined,
        tone: 'danger',
      })
    } else {
      ui.pushToast({
        title: t('script.run'),
        description: durationText.value || undefined,
        tone: 'success',
      })
    }
  } catch (cause) {
    ui.pushToast({
      title: t('script.runFailed'),
      description: cause instanceof Error ? cause.message : String(cause),
      tone: 'danger',
    })
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <div class="space-y-2">
    <label class="block">
      <span class="tool-label">{{ t('script.path') }}</span>
      <input
        v-model="series.scriptPath"
        class="mono mt-0.5 h-6 w-full rounded border border-(--border-color) bg-(--card-bg) px-1.5 text-[11px] text-(--text-primary) outline-none placeholder:text-(--text-disabled) focus:border-(--accent)"
        :placeholder="t('script.pathPlaceholder')"
      />
    </label>

    <div class="flex items-end gap-2">
      <label class="block w-20">
        <span class="tool-label">{{ t('script.timeout') }}</span>
        <input
          v-model.number="timeoutSeconds"
          type="number"
          min="1"
          class="mt-0.5 h-6 w-full rounded border border-(--border-color) bg-(--card-bg) px-1.5 text-[11px] text-(--text-primary) outline-none focus:border-(--accent)"
          :title="timeoutHint"
        />
      </label>
      <BaseButton tone="primary" :disabled="busy || !series.scriptPath" @click="run">
        <Play :size="12" />
        {{ busy ? t('script.running') : t('script.run') }}
      </BaseButton>
    </div>

    <div class="flex flex-wrap items-center gap-2">
      <a
        class="flex items-center gap-1 text-[11px] text-(--accent) hover:underline"
        href="/api/script/types"
        download
      >
        <FileCode2 :size="12" />
        {{ t('script.types') }}
      </a>
      <a
        class="flex items-center gap-1 text-[11px] text-(--accent) hover:underline"
        href="/api/script/example"
        download
      >
        <Download :size="12" />
        {{ t('script.example') }}
      </a>
    </div>

    <div v-if="outcome" class="space-y-1">
      <div class="flex items-center gap-2 text-[10px] text-(--text-muted)">
        <span v-if="outcome.exitCode !== undefined">
          {{ t('script.exitCode') }}: <span class="mono">{{ outcome.exitCode }}</span>
        </span>
        <span v-if="durationText"
          >{{ t('script.duration') }}: <span class="mono">{{ durationText }}</span></span
        >
      </div>
      <div v-for="channel in ['stdout', 'stderr'] as const" :key="channel" class="space-y-0.5">
        <p class="tool-label">{{ t(`script.${channel}`) }}</p>
        <pre
          class="mono max-h-32 overflow-auto rounded border border-(--border-color) bg-(--card-bg-soft) p-1.5 text-[10px] whitespace-pre-wrap text-(--text-secondary)"
          >{{ outcome[channel]?.trim() || t('script.noOutput') }}</pre
        >
      </div>
    </div>
  </div>
</template>
