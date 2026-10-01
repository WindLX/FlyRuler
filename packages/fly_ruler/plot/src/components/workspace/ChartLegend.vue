<script setup lang="ts">
/**
 * 图例条：展示各曲线的颜色、线型与可见性。
 */
defineProps<{
  /** 图例项列表。 */
  items: Array<{
    /** 曲线唯一键。 */
    key: string
    /** 展示标签。 */
    label: string
    /** 曲线颜色。 */
    color: string
    /** 线型：`solid`/`dashed`/`dotted`。 */
    linePattern: string
    /** 是否可见。 */
    visible: boolean
  }>
}>()
</script>

<template>
  <div class="flex flex-wrap gap-2">
    <div
      v-for="item in items"
      :key="item.key"
      class="flex max-w-full min-w-0 items-center gap-2 rounded-full border border-(--border-color) bg-(--card-bg-soft) px-3 py-1.5 text-xs"
      :class="item.visible ? 'text-(--text-secondary)' : 'opacity-50'"
      :title="item.label"
    >
      <span
        class="h-2.5 w-5 rounded-full"
        :style="{
          background: item.color,
          borderBottom:
            item.linePattern === 'dashed'
              ? '2px dashed currentColor'
              : item.linePattern === 'dotted'
                ? '2px dotted currentColor'
                : '2px solid currentColor',
        }"
      />
      <span class="mono max-w-60 min-w-0 truncate">{{ item.label }}</span>
    </div>
  </div>
</template>
