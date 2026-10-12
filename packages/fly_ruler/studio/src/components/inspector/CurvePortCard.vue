<script setup lang="ts">
/**
 * 曲线端口卡：把一条曲线对应的模型端口渲染成与 Graph 检视面板一致的完整卡片。
 *
 * 只展示可追溯的精确模型端口；推断匹配作为未关联处理并给出原因。
 */
import { computed, watch } from 'vue'
import { useI18n } from 'vue-i18n'

import { MetaCard, type MetaChip } from '@ui'

import { useArtifactStore } from '@/stores/artifactStore'

const props = defineProps<{
  /** 数据源 id（记录文件路径）。 */
  sourceId: string
  /** 列名，形如 `x:position[0]`。 */
  column: string
}>()
const emit = defineEmits<{
  locate: [target: { resourceId: string; identity: string; portPath: string }]
}>()

const artifacts = useArtifactStore()
const { t } = useI18n()
watch(
  () => props.sourceId,
  (id) => {
    void artifacts.ensure(id)
  },
  { immediate: true },
)

const port = computed(() =>
  confidence.value === 'exact' ? artifacts.portFor(props.sourceId, props.column) : undefined,
)
const confidence = computed(() => artifacts.confidenceFor(props.sourceId, props.column))

/** 端口卡的 chip 行：数据类型、维度、单位、类别与流形。 */
const chips = computed<MetaChip[]>(() => {
  const current = port.value
  if (!current) return []
  const list: MetaChip[] = []
  if (current.dtype) list.push({ text: `${current.dtype}`, mono: true })
  if (current.dim && current.dim.length > 0) {
    list.push({ text: `[${current.dim.join(',')}]`, mono: true })
  }
  if (current.unit) list.push({ text: current.unit })
  if (current.kind) list.push({ text: current.kind, mono: true })
  if (current.manifold) {
    list.push({
      text: current.representation
        ? `${current.manifold} / ${current.representation}`
        : current.manifold,
      tone: 'warning',
    })
  }
  return list
})

const title = computed(() => port.value?.name ?? props.column)
const description = computed(
  () =>
    port.value?.description ??
    artifacts.warningsFor(props.sourceId)[0] ??
    t('sourceLibrary.noExactModelLink'),
)
const exactTarget = computed(() => {
  const match = artifacts.matchesBySource[props.sourceId]?.[props.column]
  const resolution = artifacts.resolutions[props.sourceId]
  if (confidence.value !== 'exact' || !match?.modelResourceId || !match.modelIdentity) return null
  if (
    resolution?.modelResourceId !== match.modelResourceId ||
    resolution.modelIdentity !== match.modelIdentity
  )
    return null
  return {
    resourceId: match.modelResourceId,
    identity: match.modelIdentity,
    portPath: match.portPath,
  }
})
</script>

<template>
  <MetaCard
    density="comfortable"
    :title="title"
    :subtitle="port?.path"
    :chips="chips"
    :description="description"
    :default-value="port?.default_value"
  >
    <template #extra>
      <button v-if="exactTarget" class="locate-port" @click="emit('locate', exactTarget)">
        {{ t('inspector.locateModelPort') }}
      </button>
      <span v-if="!exactTarget" class="text-(--text-muted)">{{
        t('sourceLibrary.noExactModelLink')
      }}</span>
    </template>
  </MetaCard>
</template>

<style scoped>
.locate-port {
  color: var(--accent);
  border: 0;
  background: transparent;
  cursor: pointer;
  font-size: 11px;
}
</style>
