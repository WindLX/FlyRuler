<script setup lang="ts">
/**
 * 空状态占位：展示图标、标题、描述与操作区插槽。
 */
defineProps<{
  /** 主标题。 */
  title: string
  /** 补充说明。 */
  description: string
}>()
</script>

<template>
  <div
    class="flex h-full min-h-32 flex-col items-center justify-center gap-2 border border-dashed border-(--border-color) bg-(--card-bg-soft) p-3 text-center"
  >
    <div class="rounded-[3px] border border-(--border-color) bg-(--panel-muted) p-2">
      <slot name="icon" />
    </div>
    <div class="space-y-1">
      <h3 class="text-xs font-semibold text-(--text-primary)">{{ title }}</h3>
      <p class="max-w-xs text-[11px] text-(--text-muted)">{{ description }}</p>
    </div>
    <slot name="actions" />
  </div>
</template>
