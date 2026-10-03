<script setup lang="ts">
// 本文件职责：统一的端口卡片。块的端口分组、子系统的暴露端口列表与连接检视的
// 两端都复用同一份排版，因为它们描述的是同一件事。
import type { PortData } from '@/types'
import { formatIrValue, isComplexIrValue } from '@/utils/payload'

/**
 * 组件对外属性。
 *
 * @property name 端口名，卡片主行。
 * @property port 端口声明；缺省时只渲染名称与 `portRef`。
 * @property label 左上角的类别标签，例如连接的「源」「目标」。
 * @property portRef 端口引用，例如 `system::u`；缺省时不渲染。
 * @property fallbackDescription 描述为空时展示的兜底文本，缺省不渲染描述行。
 */
defineProps<{
  name: string
  port?: PortData | null
  label?: string
  portRef?: string
  fallbackDescription?: string
}>()
</script>

<template>
  <div class="rounded border border-(--border-color) bg-(--card-bg) px-2 py-1">
    <div v-if="label" class="text-[10px] font-semibold text-(--text-disabled) uppercase">
      {{ label }}
    </div>
    <div class="flex min-w-0 flex-wrap items-baseline gap-1.5">
      <span class="text-[11px] font-medium wrap-anywhere text-(--text-primary)">{{ name }}</span>
      <span v-if="portRef" class="font-mono text-[10px] wrap-anywhere text-(--text-muted)">{{
        portRef
      }}</span>
    </div>
    <div v-if="port" class="mt-0.5 flex min-w-0 flex-wrap items-center gap-1.5">
      <span class="font-mono text-[10px] text-(--text-disabled)">{{ port.dtype }}</span>
      <span class="font-mono text-[10px] text-(--text-disabled)"
        >[{{ port.dim?.join(',') || '-' }}]</span
      >
      <span v-if="port.unit" class="text-[10px] text-(--text-muted)">{{ port.unit }}</span>
      <span
        v-if="port.manifold"
        class="rounded bg-(--warning)/10 px-1 py-px text-[10px] text-(--warning)"
        >{{ port.manifold
        }}<template v-if="port.representation"> / {{ port.representation }}</template></span
      >
    </div>
    <div
      v-if="port?.description || fallbackDescription"
      class="mt-0.5 text-[10px] leading-4 wrap-anywhere text-(--text-muted)"
    >
      {{ port?.description || fallbackDescription }}
    </div>
    <div v-if="port?.default_value !== undefined" class="mt-0.5">
      <pre
        v-if="isComplexIrValue(port.default_value)"
        class="max-h-36 overflow-y-auto rounded bg-(--card-bg-soft) p-1.5 font-mono text-[10px] wrap-anywhere whitespace-pre-wrap text-(--text-secondary)"
        >{{ formatIrValue(port.default_value) }}</pre
      >
      <code
        v-else
        class="inline-block max-w-full rounded bg-(--card-bg-soft) px-1 py-px font-mono text-[10px] wrap-anywhere whitespace-pre-wrap text-(--text-muted)"
        >= {{ formatIrValue(port.default_value) }}</code
      >
    </div>
  </div>
</template>
