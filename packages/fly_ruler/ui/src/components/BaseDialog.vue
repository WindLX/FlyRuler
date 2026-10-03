<script setup lang="ts">
// 本文件职责：通用确认对话框，`open` 为真时以 `teleport` 覆盖全屏，确认/取消通过事件抛出。
//
// 按钮文案由消费方传入（`confirmLabel`/`cancelLabel`），组件本身不读多语言资源。
import BaseButton from './BaseButton.vue'

/**
 * 组件对外属性。
 *
 * @property open 是否显示对话框。
 * @property title 标题文案。
 * @property description 描述文案。
 * @property confirmLabel 确认按钮文案。
 * @property cancelLabel 取消按钮文案。
 * @property tone 确认按钮语气，缺省 `default`（即主色按钮）。
 */
defineProps<{
  open: boolean
  title: string
  description: string
  confirmLabel: string
  cancelLabel: string
  tone?: 'default' | 'danger'
}>()

/**
 * 组件对外事件。
 *
 * @event cancel 点击取消按钮。
 * @event confirm 点击确认按钮。
 */
defineEmits<{
  cancel: []
  confirm: []
}>()
</script>

<template>
  <teleport to="body">
    <div
      v-if="open"
      class="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/70 px-4"
    >
      <div
        class="w-full max-w-sm rounded-md border border-(--border-color) bg-(--panel-bg) p-3 shadow-(--shadow-elevated)"
      >
        <div class="space-y-1">
          <h2 class="text-sm font-semibold text-(--text-primary)">{{ title }}</h2>
          <p class="text-[11px] leading-4 text-(--text-secondary)">{{ description }}</p>
        </div>
        <div class="mt-3 flex justify-end gap-1">
          <BaseButton tone="ghost" @click="$emit('cancel')">{{ cancelLabel }}</BaseButton>
          <BaseButton :tone="tone === 'danger' ? 'danger' : 'primary'" @click="$emit('confirm')">
            {{ confirmLabel }}
          </BaseButton>
        </div>
      </div>
    </div>
  </teleport>
</template>
