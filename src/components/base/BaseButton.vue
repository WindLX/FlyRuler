<script setup lang="ts">
import { computed } from 'vue'

const props = withDefaults(
  defineProps<{
    tone?: 'default' | 'primary' | 'success' | 'danger' | 'ghost'
    size?: 'sm' | 'md'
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
