<script setup lang="ts">
/**
 * 曲线端口卡：把一条曲线对应的模型端口渲染成与 Graph 检视面板一致的完整卡片。
 *
 * 关联状态分三档：`exact`（唯一命中）、`inferred`（按类别与执行顺序推断）、
 * `unlinked`（未关联到编译产物）。未关联时给出显式说明，绝不静默。
 */
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'

import { MetaCard, type MetaChip } from '@ui'

import { useArtifactStore } from '@/stores/artifactStore'

const props = defineProps<{
  /** 数据源 id（记录文件路径）。 */
  sourceId: string
  /** 列名，形如 `x:position[0]`。 */
  column: string
}>()

const artifacts = useArtifactStore()
const { t } = useI18n()

const port = computed(() => artifacts.portFor(props.sourceId, props.column))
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
const description = computed(() => port.value?.description ?? t('inspector.portUnlinkedHint'))
</script>

<template>
  <MetaCard
    :label="t('inspector.portDetails')"
    :title="title"
    :subtitle="port?.path"
    :chips="chips"
    :description="description"
    :default-value="port?.default_value"
  >
    <template #extra>
      <p class="mt-1 flex items-center gap-1 text-[10px]">
        <span
          class="rounded px-1 py-px font-semibold"
          :class="{
            'bg-(--accent-soft) text-(--accent)': confidence === 'exact',
            'bg-(--warning)/10 text-(--warning)': confidence === 'inferred',
            'bg-(--card-bg-soft) text-(--text-disabled)': confidence === 'unlinked',
          }"
        >
          {{ t(`sourceLibrary.confidence.${confidence}`) }}
        </span>
        <span v-if="confidence === 'inferred'" class="text-(--text-muted)">
          {{ t('inspector.portInferred') }}
        </span>
        <span v-else-if="confidence === 'unlinked'" class="text-(--text-muted)">
          {{ t('inspector.portUnlinkedHint') }}
        </span>
        <span v-else-if="!port" class="text-(--text-muted)">{{ t('inspector.portMissing') }}</span>
      </p>
    </template>
  </MetaCard>
</template>
