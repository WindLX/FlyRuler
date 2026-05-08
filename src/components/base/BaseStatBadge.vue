<script setup lang="ts">
import { computed } from 'vue'

const props = withDefaults(
  defineProps<{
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
      'inline-flex items-center rounded-full border px-2.5 py-1 text-[11px] font-medium tracking-wide',
      toneClass,
    ]"
  >
    <slot />
  </span>
</template>
