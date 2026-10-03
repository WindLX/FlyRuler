<script setup lang="ts">
// 本文件职责：子系统节点，展示对外端口与规模统计，双击下钻。
import { computed } from 'vue'
import { Handle, Position } from '@vue-flow/core'
import type { GraphNode } from '@/types'
import { useI18n } from 'vue-i18n'

/**
 * 组件对外属性。
 *
 * @property data 子系统节点视图数据，含对外暴露的输入输出与块数量统计。
 * @property selected 是否为当前选中节点，缺省 `false`。
 * @property related 是否为与当前选中项关联的节点（弱高亮），缺省 `false`。
 */
const props = defineProps<{
  data: GraphNode['data']
  selected?: boolean
  related?: boolean
}>()
const { t } = useI18n()

/**
 * 组件对外事件。
 *
 * @event enter 双击节点请求下钻进入该子系统。
 */
const emit = defineEmits<{
  (e: 'enter'): void
}>()

function onDoubleClick() {
  emit('enter')
}

const inputs = computed(() => props.data.ports?.filter((p) => p.kind === 'input') ?? [])
const outputs = computed(() => props.data.ports?.filter((p) => p.kind === 'output') ?? [])
</script>

<template>
  <div
    class="w-50 cursor-pointer rounded-lg border bg-(--card-bg) shadow-(--shadow-soft) transition-all hover:shadow-(--shadow-elevated)"
    :class="
      selected
        ? 'border-(--accent) ring-2 ring-(--accent-soft)'
        : related
          ? 'border-(--accent-soft) ring-1 ring-(--accent-soft)'
          : 'border-(--border-color)'
    "
    @dblclick="onDoubleClick"
  >
    <div class="rounded-t-lg border-b border-(--border-color) bg-(--card-bg-soft) px-3 py-2">
      <span
        class="rounded px-1.5 py-0.5 text-[10px] font-semibold tracking-wide"
        style="
          color: var(--node-subsystem);
          background: color-mix(in srgb, var(--node-subsystem) 15%, transparent);
        "
        >SUB</span
      >
      <div class="mt-1 truncate text-xs font-semibold text-(--text-primary)">
        {{ data.name }}
      </div>
      <div class="mt-1 text-[10px] text-(--text-muted)">
        {{
          t('inspector.blocksAndSubsystems', {
            b: data.blockCount,
            s: data.subsystemCount,
          })
        }}
      </div>
    </div>

    <div class="space-y-0.5 px-2 py-1.5">
      <div
        v-for="port in inputs"
        :key="port.name"
        class="relative flex items-center justify-start gap-1.5 py-0.5 text-[11px]"
      >
        <Handle
          :id="port.name"
          type="target"
          :position="Position.Left"
          class="-left-2! h-2! w-2! rounded-full! bg-(--success)! shadow-(--shadow-elevated)!"
        />
        <span
          class="shrink-0 rounded bg-(--success)/10 px-1 py-px text-[10px] font-semibold text-(--success)"
          >IN</span
        >
        <span class="truncate text-(--text-secondary)">{{ port.name }}</span>
        <span class="shrink-0 font-mono text-[10px] text-(--text-disabled)"
          >[{{ port.dim?.join(',') || '-' }}]</span
        >
      </div>

      <div
        v-for="port in outputs"
        :key="port.name"
        class="relative flex items-center justify-end gap-1.5 py-0.5 text-[11px]"
      >
        <span class="shrink-0 font-mono text-[10px] text-(--text-disabled)"
          >[{{ port.dim?.join(',') || '-' }}]</span
        >
        <span class="truncate text-(--text-secondary)">{{ port.name }}</span>
        <span
          class="shrink-0 rounded bg-(--accent)/10 px-1 py-px text-[10px] font-semibold text-(--accent)"
          >OUT</span
        >
        <Handle
          :id="port.name"
          type="source"
          :position="Position.Right"
          class="-right-2! h-2! w-2! rounded-full! bg-(--accent)! shadow-(--shadow-elevated)!"
        />
      </div>

      <div
        v-if="inputs.length === 0 && outputs.length === 0"
        class="py-0.5 text-xs text-(--text-muted)"
      >
        {{ t('graph.noExposedPorts') }}
      </div>
    </div>
  </div>
</template>
