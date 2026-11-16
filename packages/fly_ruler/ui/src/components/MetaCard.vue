<script setup lang="ts">
// 本文件职责：元信息卡片外壳。Graph 的端口卡片与 Plot 的端口摘要/完整卡片描述的是
// 同一件事（一个模型端口或一条曲线对应的端口），因此共享同一份五段式排版。
//
// 组件只负责排版：文案与数值全部由调用方传入，`defaultValue` 的展开规则复用
// `utils/payload.ts`，因此这里不需要知道 IR 以外的任何应用概念。
import { computed } from 'vue'
import type { MetaChip } from '../types'
import {
  formatIrValue,
  isComplexIrValue,
  isExpandableIrValue,
  previewDefaultValue,
} from '../utils/payload'

/**
 * 组件对外属性。
 *
 * @property label 左上角的类别标签，例如端口的种类或连接的「源」。
 * @property title 卡片主行标题，通常是端口名或列名。
 * @property subtitle 主行右侧的等宽文本，通常是 `owner::port` 引用。
 * @property chips 主行下方的同行小标签。
 * @property description 描述文本。
 * @property fallbackDescription 描述为空时展示的兜底文本，缺省则不渲染描述行。
 * @property defaultValue 端口默认值；为 `undefined` 时整块不渲染。
 * @property compact 精简模式：收缩内边距，供数据源卡片内的叶子行使用。
 */
const props = withDefaults(
  defineProps<{
    label?: string
    title: string
    subtitle?: string
    chips?: MetaChip[]
    description?: string
    fallbackDescription?: string
    defaultValue?: unknown
    compact?: boolean
    density?: 'compact' | 'comfortable'
  }>(),
  {
    label: undefined,
    subtitle: undefined,
    chips: undefined,
    description: undefined,
    fallbackDescription: undefined,
    defaultValue: undefined,
    compact: false,
    density: 'compact',
  },
)

/** 同行小标签；调用方可用 `chips` 插槽完全接管这一行。 */
const visibleChips = computed(() => props.chips ?? [])

/** 描述行最终展示的文本：显式描述优先，其次兜底描述。 */
const descriptionText = computed(() => props.description || props.fallbackDescription || '')

/** 是否渲染默认值块。 */
const hasDefaultValue = computed(() => props.defaultValue !== undefined)
</script>

<template>
  <div
    class="meta-card rounded border border-(--border-color) bg-(--card-bg)"
    :class="[
      compact ? 'px-1.5 py-1' : 'px-2 py-1',
      { 'meta-card-comfortable': density === 'comfortable' },
    ]"
  >
    <div v-if="label" class="text-[10px] font-semibold text-(--text-disabled) uppercase">
      {{ label }}
    </div>
    <div class="flex min-w-0 flex-wrap items-baseline gap-1.5">
      <span class="meta-card-title text-[11px] font-medium wrap-anywhere text-(--text-primary)">{{
        title
      }}</span>
      <span v-if="subtitle" class="font-mono text-[10px] wrap-anywhere text-(--text-muted)">{{
        subtitle
      }}</span>
    </div>

    <div
      v-if="$slots.chips || visibleChips.length > 0"
      class="meta-card-chips mt-0.5 flex min-w-0 flex-wrap items-center gap-1.5"
    >
      <slot name="chips">
        <template v-for="chip in visibleChips" :key="chip.text">
          <span
            v-if="chip.tone === 'warning'"
            class="rounded bg-(--warning)/10 px-1 py-px text-[10px] text-(--warning)"
            >{{ chip.text }}</span
          >
          <span
            v-else
            class="text-[10px]"
            :class="chip.mono ? 'font-mono text-(--text-disabled)' : 'text-(--text-muted)'"
            >{{ chip.text }}</span
          >
        </template>
      </slot>
    </div>

    <div
      v-if="descriptionText"
      class="meta-card-description mt-0.5 text-[10px] leading-4 wrap-anywhere text-(--text-muted)"
    >
      <slot name="description" :text="descriptionText">{{ descriptionText }}</slot>
    </div>

    <div v-if="hasDefaultValue" class="mt-0.5">
      <details v-if="isExpandableIrValue(defaultValue)" class="rounded bg-(--card-bg-soft)">
        <summary class="cursor-pointer px-1 py-px font-mono text-[10px] text-(--text-muted)">
          {{ previewDefaultValue(defaultValue) }}
        </summary>
        <pre
          class="max-h-36 overflow-y-auto p-1.5 font-mono text-[10px] wrap-anywhere whitespace-pre-wrap text-(--text-secondary)"
          >{{ formatIrValue(defaultValue) }}</pre
        >
      </details>
      <pre
        v-else-if="isComplexIrValue(defaultValue)"
        class="max-h-36 overflow-y-auto rounded bg-(--card-bg-soft) p-1.5 font-mono text-[10px] wrap-anywhere whitespace-pre-wrap text-(--text-secondary)"
        >{{ formatIrValue(defaultValue) }}</pre
      >
      <code
        v-else
        class="inline-block max-w-full rounded bg-(--card-bg-soft) px-1 py-px font-mono text-[10px] wrap-anywhere whitespace-pre-wrap text-(--text-muted)"
        >= {{ formatIrValue(defaultValue) }}</code
      >
    </div>

    <slot name="extra" />
    <slot />
  </div>
</template>

<style scoped>
.meta-card-comfortable {
  padding: 8px 10px;
  border-radius: 5px;
}
.meta-card-comfortable .meta-card-title {
  font-size: 13px;
  line-height: 18px;
  font-weight: 500;
}
.meta-card-comfortable .meta-card-chips {
  margin-top: 4px;
  gap: 6px;
}
.meta-card-comfortable .meta-card-chips span {
  font-size: 12px;
  line-height: 16px;
  padding: 1px 4px;
  border-radius: 3px;
  background: var(--card-bg-soft);
}
.meta-card-comfortable .meta-card-description {
  margin-top: 4px;
  font-size: 12px;
  line-height: 18px;
}
</style>
