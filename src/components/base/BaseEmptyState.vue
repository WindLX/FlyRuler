<script setup lang="ts">
defineProps<{
  title: string
  description: string
}>()
</script>

<template>
  <div
    class="flex h-full min-h-45 flex-col items-center justify-center gap-3 rounded-md border border-dashed border-(--border-color) bg-(--card-bg-soft) p-6 text-center"
  >
    <div class="rounded-md border border-(--border-color) bg-(--panel-muted) p-3">
      <slot name="icon" />
    </div>
    <div class="space-y-1">
      <h3 class="text-sm font-semibold text-(--text-primary)">{{ title }}</h3>
      <p class="max-w-xs text-sm text-(--text-muted)">{{ description }}</p>
    </div>
    <slot name="actions" />
  </div>
</template>
