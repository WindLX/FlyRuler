<script setup lang="ts">
/**
 * 统计徽标：小号圆角标签，用于展示计数或状态。
 */
import { computed } from 'vue'

const props = withDefaults(
  defineProps<{
    /** 色调，默认 `default`。 */
    tone?: 'default' | 'accent' | 'success' | 'warning'
  }>(),
  {
    tone: 'default',
  },
)

const toneClass = computed(() =>
  props.tone === 'accent'
    ? 'border-(--accent)/20 bg-(--accent-soft) text-(--accent)'
    : props.tone === 'success'
      ? 'border-(--success)/20 bg-(--success)/10 text-(--success)'
      : props.tone === 'warning'
        ? 'border-(--warning)/20 bg-(--warning)/10 text-(--warning)'
        : 'border-(--border-color) bg-(--card-bg) text-(--text-secondary)',
)
</script>

<template>
  <span
    :class="[
      'inline-flex h-5 items-center rounded-[3px] border px-1.5 text-[10px] font-medium',
      toneClass,
    ]"
  >
    <slot />
  </span>
</template>
