<script setup lang="ts">
/**
 * 基础按钮：统一色调、尺寸与图标模式，并处理禁用态样式。
 */
import { computed } from 'vue'

const props = withDefaults(
  defineProps<{
    /** 视觉色调，默认 `default`。 */
    tone?: 'default' | 'primary' | 'success' | 'danger' | 'ghost'
    /** 尺寸，`sm` 高 24px、`md` 高 28px。 */
    size?: 'sm' | 'md'
    /** 原生 `type` 属性，默认 `button`（避免表单误提交）。 */
    type?: 'button' | 'submit'
    /** 是否占满父容器宽度。 */
    block?: boolean
    /** 是否禁用。 */
    disabled?: boolean
    /** 仅图标模式：去掉水平内边距并固定为正方形。 */
    iconOnly?: boolean
  }>(),
  {
    tone: 'default',
    size: 'md',
    type: 'button',
    block: false,
    disabled: false,
    iconOnly: false,
  },
)

const classes = computed(() => [
  'inline-flex items-center justify-center gap-1 rounded-[3px] border transition-colors focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-(--accent)',
  props.iconOnly
    ? props.size === 'sm'
      ? 'h-6 w-6 p-0'
      : 'h-7 w-7 p-0'
    : props.size === 'sm'
      ? 'h-6 px-1.5 text-[11px]'
      : 'h-7 px-2 text-xs',
  props.block ? 'w-full' : '',
  props.tone === 'primary'
    ? 'border-(--accent) bg-(--accent) text-white hover:bg-(--accent-strong) hover:border-(--accent-strong)'
    : props.tone === 'success'
      ? 'border-(--success) bg-(--success) text-white hover:brightness-110'
      : props.tone === 'danger'
        ? 'border-(--danger) bg-(--danger) text-white hover:brightness-110'
        : props.tone === 'ghost'
          ? 'border-(--border-color) bg-transparent text-(--text-secondary) hover:border-(--border-strong) hover:bg-(--panel-muted)'
          : 'border-(--border-color) bg-(--card-bg) text-(--text-primary) hover:border-(--border-strong) hover:bg-(--panel-muted)',
  props.disabled
    ? 'cursor-not-allowed border-(--border-color) text-(--text-disabled) opacity-100'
    : '',
])
</script>

<template>
  <button :class="classes" :type="type" :disabled="disabled">
    <slot />
  </button>
</template>
