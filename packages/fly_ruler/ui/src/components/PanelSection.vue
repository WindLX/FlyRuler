<script setup lang="ts">
// 本文件职责：可折叠栏目的统一外壳，负责标题、计数、折叠箭头与展开状态。
//
// 折叠状态由消费方持有（各应用自己的界面 store），本组件只接收 `collapsed` 并抛出 `toggle`，
// 因此 Graph 与 Plot 可以共用同一套视觉，而偏好仍分别持久化。
import { ChevronDown } from 'lucide-vue-next'

/**
 * 组件对外属性。
 *
 * @property title 栏目标题。
 * @property collapsed 当前是否折叠。
 * @property sectionId 栏目 id，随 `toggle` 事件回传，便于调用方一处处理。
 * @property count 可选的条目计数，显示在标题右侧。
 */
const props = withDefaults(
  defineProps<{
    title: string
    collapsed: boolean
    sectionId?: string
    count?: number
    density?: 'compact' | 'comfortable'
  }>(),
  { sectionId: undefined, count: undefined, density: 'compact' },
)

/**
 * 组件对外事件。
 *
 * @event toggle 请求切换折叠状态，载荷为栏目 id（未传则为空串）。
 */
const emit = defineEmits<{
  toggle: [sectionId: string]
}>()

function onToggle() {
  emit('toggle', props.sectionId ?? '')
}
</script>

<template>
  <section class="mb-2" :class="{ 'panel-section-comfortable': density === 'comfortable' }">
    <button
      type="button"
      class="section-heading flex w-full items-center gap-1 rounded px-1 py-0.5 text-[11px] font-semibold tracking-wide text-(--text-muted) uppercase transition-colors hover:bg-(--card-bg-soft) hover:text-(--text-secondary)"
      :aria-expanded="!collapsed"
      @click="onToggle"
    >
      <ChevronDown
        class="h-3 w-3 shrink-0 transition-transform"
        :class="collapsed ? '-rotate-90' : ''"
      />
      <slot name="icon" />
      <span class="truncate">{{ title }}</span>
      <span
        v-if="count !== undefined"
        class="ml-auto shrink-0 font-mono text-[10px] font-normal text-(--text-disabled)"
        >{{ count }}</span
      >
    </button>
    <div v-if="!collapsed" class="section-content mt-0.5 space-y-0.5">
      <slot />
    </div>
  </section>
</template>

<style scoped>
.panel-section-comfortable {
  margin: 0;
  border-bottom: 1px solid var(--border-color);
}
.panel-section-comfortable .section-heading {
  height: 38px;
  padding: 0 12px;
  gap: 7px;
  border-radius: 0;
  font-size: 13px;
  line-height: 20px;
  letter-spacing: 0;
  text-transform: none;
  color: var(--text-primary);
}
.panel-section-comfortable .section-content {
  margin: 0;
  padding: 0 12px 14px;
}
</style>
