<script setup lang="ts">
// 本文件职责：Graph 左侧栏可折叠栏目的外壳。视觉与交互由共享 UI 层提供，这里把 Graph 的
// 折叠偏好（`useUiStore` 持久化到 localStorage）接上去，并保留既有调用点的属性与插槽约定。
import { PanelSection } from '@ui'
import { useUiStore } from '@/modelgraph/stores/uiStore'
import type { PanelSectionId } from '@/modelgraph/stores/uiStore'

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
  <PanelSection
    :title="title"
    :count="count"
    :section-id="sectionId"
    :collapsed="uiStore.isSectionCollapsed(sectionId)"
    @toggle="uiStore.toggleSection(sectionId)"
  >
    <template #icon>
      <slot name="icon" />
    </template>
    <slot />
  </PanelSection>
</template>
