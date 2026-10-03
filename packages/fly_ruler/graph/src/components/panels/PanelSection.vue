<script setup lang="ts">
// 本文件职责：左侧栏可折叠栏目的统一外壳，负责标题、计数、折叠箭头与展开状态。
import { ChevronDown } from 'lucide-vue-next'
import { useUiStore } from '@/stores/uiStore'
import type { PanelSectionId } from '@/stores/uiStore'

/**
 * 组件对外属性。
 *
 * @property sectionId 栏目 id，折叠状态以它持久化到 localStorage。
 * @property title 栏目标题。
 * @property count 可选的条目计数，显示在标题右侧。
 */
defineProps<{
  sectionId: PanelSectionId
  title: string
  count?: number
}>()

const uiStore = useUiStore()
</script>

<template>
  <section class="mb-2">
    <button
      type="button"
      class="flex w-full items-center gap-1 rounded px-1 py-0.5 text-[11px] font-semibold tracking-wide text-(--text-muted) uppercase transition-colors hover:bg-(--card-bg-soft) hover:text-(--text-secondary)"
      :aria-expanded="!uiStore.isSectionCollapsed(sectionId)"
      @click="uiStore.toggleSection(sectionId)"
    >
      <ChevronDown
        class="h-3 w-3 shrink-0 transition-transform"
        :class="uiStore.isSectionCollapsed(sectionId) ? '-rotate-90' : ''"
      />
      <slot name="icon" />
      <span class="truncate">{{ title }}</span>
      <span
        v-if="count !== undefined"
        class="ml-auto shrink-0 font-mono text-[10px] font-normal text-(--text-disabled)"
        >{{ count }}</span
      >
    </button>
    <div v-if="!uiStore.isSectionCollapsed(sectionId)" class="mt-0.5 space-y-0.5">
      <slot />
    </div>
  </section>
</template>
