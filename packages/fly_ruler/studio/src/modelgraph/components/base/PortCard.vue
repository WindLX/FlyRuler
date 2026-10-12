<script setup lang="ts">
// 本文件职责：Graph 的端口卡片。排版由共享 UI 层的 `MetaCard` 提供（五段式：类别、标题行、
// 标签行、描述、默认值），这里只把 IR 端口声明映射成卡片字段。块的端口分组、子系统的暴露
// 端口列表与连接检视的两端都复用本组件，因为它们描述的是同一件事。
import { computed } from 'vue'
import { MetaCard, type MetaChip } from '@ui'
import type { PortData } from '@/modelgraph/types'
import { useSystemStore } from '@/modelgraph/stores/systemStore'

/**
 * 组件对外属性。
 *
 * @property name 端口名，卡片主行。
 * @property port 端口声明；缺省时只渲染名称与 `portRef`。
 * @property label 左上角的类别标签，例如连接的「源」「目标」。
 * @property portRef 端口引用，例如 `system::u`；缺省时不渲染。
 * @property fallbackDescription 描述为空时展示的兜底文本，缺省不渲染描述行。
 */
const props = defineProps<{
  name: string
  port?: PortData | null
  label?: string
  portRef?: string
  fallbackDescription?: string
}>()
const system = useSystemStore()
const highlighted = computed(() =>
  Boolean(props.port?.path && system.selectedPortPath === props.port.path),
)

/**
 * 端口的数据类型、维度、单位与流形，按信息密度从高到低排列。
 *
 * @returns 供 `MetaCard` 渲染的小标签；没有端口声明时为空数组。
 */
const chips = computed<MetaChip[]>(() => {
  const port = props.port
  if (!port) return []
  const items: MetaChip[] = [
    { text: port.dtype, mono: true },
    { text: `[${port.dim?.join(',') || '-'}]`, mono: true },
  ]
  if (port.unit) items.push({ text: port.unit })
  if (port.manifold) {
    items.push({
      text: port.representation ? `${port.manifold} / ${port.representation}` : port.manifold,
      tone: 'warning',
    })
  }
  return items
})
</script>

<template>
  <MetaCard
    :label="label"
    :title="name"
    :subtitle="portRef"
    :chips="chips"
    :description="port?.description"
    :fallback-description="fallbackDescription"
    :default-value="port?.default_value"
    :class="{ 'port-trace-highlight': highlighted }"
  />
</template>

<style scoped>
.port-trace-highlight {
  outline: 2px solid var(--accent);
  outline-offset: 1px;
  border-radius: 5px;
}
</style>
