<script setup lang="ts">
// 本文件职责：层级面包屑，展示当前下钻路径、支持点击回退，并提供路径跳转输入框。
import { computed, ref } from 'vue'
import { ChevronRight, Home } from 'lucide-vue-next'
import { useSystemStore } from '@/modelgraph/stores/systemStore'
import { useModelGraphI18n } from '@/modelgraph/i18n/useModelGraphI18n'
import { BaseCombobox } from '@ui'

const { t } = useModelGraphI18n()
const systemStore = useSystemStore()

/** 输入框中的原始文本，跳转成功后清空。 */
const query = ref('')

const items = computed(() => systemStore.breadcrumbEntries)

const suggestions = computed(() => systemStore.suggestPaths(query.value, 8))

const options = computed(() =>
  suggestions.value.map((option) => ({
    value: option.path,
    label: option.label,
    hint: option.path,
  })),
)

/** 输入为非空且既无候选也不能直接命中路径时，标红提示。 */
const invalid = computed(() => {
  const text = query.value.trim()
  if (!text) return false
  if (suggestions.value.some((option) => option.path === text || option.name === text)) {
    return false
  }
  return suggestions.value.length === 0
})

function navigateTo(level: number) {
  query.value = ''
  systemStore.navigateToLevel(level)
}

function jump(target: string) {
  if (systemStore.jumpToPath(target)) query.value = ''
}
</script>

<template>
  <nav
    class="flex min-w-0 items-center gap-1 rounded-md border border-(--border-color) bg-(--card-bg) px-1.5 py-1 text-[11px] shadow-(--shadow-soft)"
  >
    <button
      class="flex h-6 w-6 shrink-0 cursor-pointer items-center justify-center rounded border border-transparent text-(--text-muted) transition-colors hover:border-(--border-color) hover:bg-(--panel-muted) hover:text-(--text-secondary)"
      :title="t('breadcrumb.root')"
      @click="navigateTo(0)"
    >
      <Home class="h-3 w-3" />
    </button>
    <template v-for="item in items.slice(1)" :key="item.level">
      <ChevronRight class="h-3 w-3 shrink-0 text-(--text-disabled)" />
      <button
        class="max-w-36 min-w-0 cursor-pointer truncate rounded px-1.5 py-0.5 transition-colors disabled:cursor-default"
        :class="[
          item.isLast
            ? 'bg-(--accent-soft) font-semibold text-(--accent)'
            : 'text-(--text-muted) hover:bg-(--panel-muted) hover:text-(--text-secondary)',
        ]"
        :disabled="item.isLast"
        :title="item.path"
        @click="!item.isLast && navigateTo(item.level)"
      >
        {{ item.name }}
      </button>
    </template>
    <div class="ml-auto w-40 shrink-0" :title="t('breadcrumb.hint')">
      <BaseCombobox
        v-model="query"
        :options="options"
        :placeholder="t('breadcrumb.placeholder')"
        :aria-label="t('breadcrumb.placeholder')"
        :invalid="invalid"
        @select="jump"
        @submit="jump"
      />
    </div>
  </nav>
</template>
