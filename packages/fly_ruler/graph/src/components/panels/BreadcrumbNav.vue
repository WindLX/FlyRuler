<script setup lang="ts">
// 本文件职责：层级面包屑，展示当前下钻路径并支持点击回退。
import { computed } from 'vue'
import { ChevronRight, Home } from 'lucide-vue-next'
import { useSystemStore } from '@/stores/systemStore'
import { useI18n } from 'vue-i18n'

const { t } = useI18n()
const systemStore = useSystemStore()

const items = computed(() => {
  const bc = systemStore.breadcrumb
  return bc.map((name, idx) => ({
    name,
    level: idx,
    isLast: idx === bc.length - 1,
  }))
})

function navigateTo(level: number) {
  systemStore.navigateToLevel(level)
}
</script>

<template>
  <nav
    class="flex min-w-0 items-center gap-1 rounded-md border border-(--border-color) bg-(--card-bg) px-2 py-1.5 text-sm shadow-(--shadow-soft)"
  >
    <button
      class="flex h-7 w-7 cursor-pointer items-center justify-center rounded border border-transparent text-(--text-muted) transition-colors hover:border-(--border-color) hover:bg-(--panel-muted) hover:text-(--text-secondary)"
      :title="t('breadcrumb.root')"
      @click="navigateTo(0)"
    >
      <Home class="h-3.5 w-3.5" />
    </button>
    <template v-for="item in items.slice(1)" :key="item.level">
      <ChevronRight class="h-3.5 w-3.5 text-(--text-disabled)" />
      <button
        class="max-w-48 min-w-0 cursor-pointer truncate rounded px-2 py-1 text-xs transition-colors disabled:cursor-default"
        :class="[
          item.isLast
            ? 'bg-(--accent-soft) font-semibold text-(--accent)'
            : 'text-(--text-muted) hover:bg-(--panel-muted) hover:text-(--text-secondary)',
        ]"
        :disabled="item.isLast"
        :title="item.name"
        @click="!item.isLast && navigateTo(item.level)"
      >
        {{ item.name }}
      </button>
    </template>
  </nav>
</template>
