<script setup lang="ts">
/**
 * 通用确认对话框：`open` 为真时以 `teleport` 覆盖全屏，确认/取消通过事件抛出。
 */
import { useI18n } from 'vue-i18n'
import BaseButton from './BaseButton.vue'

defineProps<{
  /** 是否显示对话框。 */
  open: boolean
  /** 标题文案。 */
  title: string
  /** 描述文案。 */
  description: string
  /** 确认按钮色调，默认 `default`（即主色）。 */
  tone?: 'default' | 'danger'
}>()

defineEmits<{
  /** 点击取消按钮。 */
  cancel: []
  /** 点击确认按钮。 */
  confirm: []
}>()

const { t } = useI18n()
</script>

<template>
  <teleport to="body">
    <div
      v-if="open"
      class="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/70 px-4"
    >
      <div class="panel-surface w-full max-w-sm rounded-[3px] p-3">
        <div class="space-y-1">
          <h2 class="text-sm font-semibold text-(--text-primary)">{{ title }}</h2>
          <p class="text-[11px] leading-4 text-(--text-secondary)">{{ description }}</p>
        </div>
        <div class="mt-3 flex justify-end gap-1">
          <BaseButton tone="ghost" @click="$emit('cancel')">{{ t('dialog.cancel') }}</BaseButton>
          <BaseButton :tone="tone === 'danger' ? 'danger' : 'primary'" @click="$emit('confirm')">
            {{ t('dialog.confirm') }}
          </BaseButton>
        </div>
      </div>
    </div>
  </teleport>
</template>
