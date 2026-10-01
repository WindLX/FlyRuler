<script setup lang="ts">
/**
 * 提示区域：右下角堆叠展示 toast 列表，按 `tone` 选择图标与配色，可逐条关闭。
 */
import { AlertCircle, CheckCircle2, Info, TriangleAlert, X } from 'lucide-vue-next'
import { useI18n } from 'vue-i18n'
import type { ToastMessage } from '@/types'

defineProps<{
  /** 待展示的提示列表。 */
  toasts: ToastMessage[]
}>()

defineEmits<{
  /** 请求关闭指定提示。 */
  dismiss: [id: string]
}>()

const { t } = useI18n()

/** 按 tone 返回提示条的边框与配色类名。 */
function toneClass(tone?: ToastMessage['tone']) {
  if (tone === 'success') {
    return 'border-(--success)/35 bg-(--panel-elevated) text-(--text-primary)'
  }
  if (tone === 'warning') {
    return 'border-(--warning)/35 bg-(--panel-elevated) text-(--text-primary)'
  }
  if (tone === 'danger') {
    return 'border-(--danger)/35 bg-(--panel-elevated) text-(--text-primary)'
  }
  return 'border-(--accent)/35 bg-(--panel-elevated) text-(--text-primary)'
}

/** 按 tone 返回图标颜色类名。 */
function iconClass(tone?: ToastMessage['tone']) {
  if (tone === 'success') {
    return 'text-(--success)'
  }
  if (tone === 'warning') {
    return 'text-(--warning)'
  }
  if (tone === 'danger') {
    return 'text-(--danger)'
  }
  return 'text-(--accent)'
}

/** 按 tone 返回本地化的提示等级文案。 */
function toneLabel(tone?: ToastMessage['tone']) {
  if (tone === 'success') {
    return t('toast.success')
  }
  if (tone === 'warning') {
    return t('toast.warning')
  }
  if (tone === 'danger') {
    return t('toast.danger')
  }
  return t('toast.info')
}
</script>

<template>
  <div
    data-testid="toast-region"
    class="pointer-events-none absolute right-2 bottom-2 z-40 flex w-[min(300px,calc(100%-16px))] flex-col gap-1"
  >
    <div
      v-for="toast in toasts"
      :key="toast.id"
      class="pointer-events-auto rounded-[3px] border p-2 text-[11px] shadow-(--shadow-elevated)"
      :class="toneClass(toast.tone)"
    >
      <div class="flex items-start justify-between gap-2">
        <div class="flex items-start gap-2">
          <div
            class="flex h-5 w-5 shrink-0 items-center justify-center rounded-[3px] bg-(--panel-muted)"
            :class="iconClass(toast.tone)"
          >
            <CheckCircle2 v-if="toast.tone === 'success'" class="h-3.5 w-3.5" />
            <TriangleAlert v-else-if="toast.tone === 'warning'" class="h-3.5 w-3.5" />
            <AlertCircle v-else-if="toast.tone === 'danger'" class="h-3.5 w-3.5" />
            <Info v-else class="h-3.5 w-3.5" />
          </div>
          <div class="space-y-1">
            <p class="text-[11px] font-semibold tracking-[0.12em] text-(--text-muted) uppercase">
              {{ toneLabel(toast.tone) }}
            </p>
            <p class="text-[11px] font-semibold text-(--text-primary)">{{ toast.title }}</p>
            <p v-if="toast.description" class="text-[11px] text-(--text-secondary)">
              {{ toast.description }}
            </p>
          </div>
        </div>
        <button
          class="flex h-5 w-5 shrink-0 items-center justify-center rounded-[3px] border border-transparent text-(--text-muted) transition hover:border-(--border-color) hover:bg-(--panel-muted) hover:text-(--text-primary)"
          :aria-label="t('toast.close')"
          @click="$emit('dismiss', toast.id)"
        >
          <X class="h-3.5 w-3.5" />
        </button>
      </div>
    </div>
  </div>
</template>
