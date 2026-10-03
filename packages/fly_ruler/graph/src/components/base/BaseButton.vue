<script setup lang="ts">
// 本文件职责：通用按钮，按 tone/size 组合 Tailwind 类名。
import { computed } from 'vue'

/**
 * 组件对外属性。
 *
 * @property tone 视觉语气，缺省 `default`。
 * @property size 尺寸，`xs`（24px，仅用于顶栏与紧凑工具条）、`sm` 或 `md`（缺省）。
 * @property type 原生按钮的 `type`，缺省 `button`。
 * @property block 是否占满父容器宽度，缺省 `false`。
 * @property disabled 是否禁用，缺省 `false`。
 * @property iconOnly 是否只显示图标（方形按钮），缺省 `false`。
 */
const props = withDefaults(
  defineProps<{
    tone?: 'default' | 'primary' | 'success' | 'danger' | 'ghost'
    size?: 'xs' | 'sm' | 'md'
    type?: 'button' | 'submit'
    block?: boolean
    disabled?: boolean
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
  'inline-flex cursor-pointer items-center justify-center gap-2 rounded-md border transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-(--accent) focus-visible:ring-offset-0',
  props.iconOnly
    ? props.size === 'xs'
      ? 'h-6 w-6 p-0'
      : props.size === 'sm'
        ? 'h-8 w-8 p-0'
        : 'h-9 w-9 p-0'
    : props.size === 'xs'
      ? 'min-h-6 px-1.5 text-[11px]'
      : props.size === 'sm'
        ? 'min-h-8 px-2.5 text-xs'
        : 'min-h-9 px-3 text-sm',
  props.block ? 'w-full' : '',
  props.tone === 'primary'
    ? 'border-(--accent) bg-(--accent) text-white hover:border-(--accent-strong) hover:bg-(--accent-strong)'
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
