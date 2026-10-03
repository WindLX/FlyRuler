<script setup lang="ts">
// 本文件职责：渲染浮层提示列表并支持逐条关闭。
//
// 文案不写死在组件里：语气标签与关闭按钮的无障碍标签都由消费方以 `labels` 传入，
// 这样 Graph 与 Plot 各自维护自己的多语言文案，而视觉与交互共用一份实现。
import { AlertCircle, CheckCircle2, Info, TriangleAlert, X } from 'lucide-vue-next'
import type { ToastItem } from '../composables/useUiChrome'
import type { ToastLabels } from '../types'

/**
 * 组件对外属性。
 *
 * @property toasts 待显示的浮层提示列表，由界面 store 维护。
 * @property labels 语气标签与关闭按钮文案。
 */
defineProps<{
  toasts: ToastItem[]
  labels: ToastLabels
}>()

/**
 * 组件对外事件。
 *
 * @event dismiss 用户关闭某条提示时触发，载荷为该提示的 id。
 */
defineEmits<{
  dismiss: [id: string]
}>()

function toneClass(tone?: ToastItem['tone']) {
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

function iconClass(tone?: ToastItem['tone']) {
  if (tone === 'success') return 'text-(--success)'
  if (tone === 'warning') return 'text-(--warning)'
  if (tone === 'danger') return 'text-(--danger)'
  return 'text-(--accent)'
}
</script>

<template>
  <teleport to="body">
    <div class="pointer-events-none fixed top-3 right-3 z-60 flex w-full max-w-sm flex-col gap-2">
      <div
        v-for="toast in toasts"
        :key="toast.id"
        class="toast-card pointer-events-auto rounded-md border px-3 py-3 shadow-(--shadow-elevated)"
        :class="toneClass(toast.tone)"
      >
        <div class="flex items-start justify-between gap-3">
          <div class="flex min-w-0 flex-1 items-start gap-3">
            <div
              class="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-md bg-(--panel-muted)"
              :class="iconClass(toast.tone)"
            >
              <CheckCircle2 v-if="toast.tone === 'success'" class="h-4 w-4" />
              <TriangleAlert v-else-if="toast.tone === 'warning'" class="h-4 w-4" />
              <AlertCircle v-else-if="toast.tone === 'danger'" class="h-4 w-4" />
              <Info v-else class="h-4 w-4" />
            </div>
            <div class="min-w-0 flex-1 space-y-1">
              <p class="text-[11px] font-semibold tracking-[0.12em] text-(--text-muted) uppercase">
                {{
                  toast.tone === 'success'
                    ? labels.success
                    : toast.tone === 'warning'
                      ? labels.warning
                      : toast.tone === 'danger'
                        ? labels.danger
                        : labels.info
                }}
              </p>
              <p class="toast-text text-sm font-semibold text-(--text-primary)">
                {{ toast.title }}
              </p>
              <p v-if="toast.description" class="toast-text text-sm text-(--text-secondary)">
                {{ toast.description }}
              </p>
            </div>
          </div>
          <button
            class="flex h-7 w-7 shrink-0 cursor-pointer items-center justify-center rounded-md border border-transparent text-(--text-muted) transition hover:border-(--border-color) hover:bg-(--panel-muted) hover:text-(--text-primary)"
            :aria-label="labels.close"
            @click="$emit('dismiss', toast.id)"
          >
            <X class="h-4 w-4" />
          </button>
        </div>
      </div>
    </div>
  </teleport>
</template>

<style scoped>
.toast-card {
  max-height: calc(100dvh - 24px);
  overflow-y: auto;
}
.toast-text {
  overflow-wrap: anywhere;
  white-space: pre-wrap;
}
</style>
