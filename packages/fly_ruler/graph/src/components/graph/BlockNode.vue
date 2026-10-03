<script setup lang="ts">
// 本文件职责：普通块的画布节点，按端口类别渲染 handle 与默认值预览。
import { computed } from 'vue'
import { Handle, Position } from '@vue-flow/core'
import type { GraphNode } from '@/types'
import { previewDefaultValue } from '@/utils/payload'

/**
 * 组件对外属性。
 *
 * @property data 节点视图数据，含端口列表、类型 id 与语义分类。
 * @property selected 是否为当前选中节点，缺省 `false`。
 * @property related 是否为与当前选中项关联的节点（弱高亮），缺省 `false`。
 */
const props = defineProps<{
  data: GraphNode['data']
  selected?: boolean
  related?: boolean
}>()

const inputs = computed(() => props.data.ports?.filter((p) => p.kind === 'input') ?? [])
const outputs = computed(() => props.data.ports?.filter((p) => p.kind === 'output') ?? [])
const states = computed(() => props.data.ports?.filter((p) => p.kind === 'state') ?? [])
const discreteStates = computed(
  () => props.data.ports?.filter((p) => p.kind === 'discrete_state') ?? [],
)
const params = computed(() => props.data.ports?.filter((p) => p.kind === 'param') ?? [])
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
  >
    <!-- Header -->
    <div class="rounded-t-lg border-b border-(--border-color) bg-(--card-bg-soft) px-3 py-2">
      <span
        class="inline-block max-w-full truncate rounded px-1.5 py-0.5 text-xs font-medium"
        :class="`node-kind-${data.semanticKind}`"
        :title="data.typeId"
      >
        {{ data.typeId }}
      </span>
      <div class="mt-1 truncate text-xs font-semibold text-(--text-primary)">
        {{ data.name }}
      </div>
    </div>

    <div class="space-y-0.5 px-2 py-1.5">
      <!-- Inputs with handles (left) -->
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

      <!-- Outputs with handles (right) -->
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

      <!-- Separator if we have both connectable and non-connectable ports -->
      <div
        v-if="
          (states.length > 0 || discreteStates.length > 0 || params.length > 0) &&
          (inputs.length > 0 || outputs.length > 0)
        "
        class="my-1 border-t border-(--border-color)"
      />

      <!-- States (info only, no handles) -->
      <div
        v-for="port in states"
        :key="port.name"
        class="flex items-center gap-1.5 px-2 py-0.5 text-[10px]"
      >
        <span
          class="shrink-0 rounded bg-(--warning)/10 px-1 py-px text-[10px] font-semibold text-(--warning)"
        >
          {{ port.kind === 'discrete_state' ? 'XD' : 'X' }}
        </span>
        <span class="flex-1 truncate text-(--text-muted)">{{ port.name }}</span>
        <span class="shrink-0 font-mono text-[9px] text-(--text-disabled)"
          >[{{ port.dim?.join(',') || '-' }}]</span
        >
        <span v-if="port.manifold" class="shrink-0 font-mono text-[9px] text-(--warning)/70"
          >{{ port.manifold
          }}<template v-if="port.representation">/{{ port.representation }}</template></span
        >
      </div>

      <!-- Discrete states (info only, no handles) -->
      <div
        v-for="port in discreteStates"
        :key="port.name"
        class="flex items-center gap-1.5 px-2 py-0.5 text-[10px]"
      >
        <span
          class="shrink-0 rounded bg-(--warning)/10 px-1 py-px text-[10px] font-semibold text-(--warning)"
        >
          XD
        </span>
        <span class="flex-1 truncate text-(--text-muted)">{{ port.name }}</span>
        <span class="shrink-0 font-mono text-[9px] text-(--text-disabled)"
          >[{{ port.dim?.join(',') || '-' }}]</span
        >
      </div>

      <!-- Params (info only, no handles) -->
      <div
        v-for="port in params"
        :key="port.name"
        class="flex items-center gap-1.5 px-2 py-0.5 text-[10px]"
      >
        <span
          class="shrink-0 rounded bg-(--text-disabled)/10 px-1 py-px text-[10px] font-semibold text-(--text-disabled)"
          >P</span
        >
        <span class="flex-1 truncate text-(--text-muted)">{{ port.name }}</span>
        <span class="shrink-0 font-mono text-[9px] text-(--text-disabled)"
          >[{{ port.dim?.join(',') || '-' }}]</span
        >
        <span
          v-if="port.default_value !== undefined"
          class="truncate font-mono text-[9px] text-(--text-muted)"
          >={{ previewDefaultValue(port.default_value) }}</span
        >
      </div>
    </div>
  </div>
</template>

<style scoped>
.node-kind-block {
  color: var(--node-block);
  background: color-mix(in srgb, var(--node-block) 12%, transparent);
}

.node-kind-expr {
  color: var(--node-expression);
  background: color-mix(in srgb, var(--node-expression) 12%, transparent);
}

.node-kind-effect {
  color: var(--node-effect);
  background: color-mix(in srgb, var(--node-effect) 12%, transparent);
}

.node-kind-jacobian {
  color: var(--node-jacobian);
  background: color-mix(in srgb, var(--node-jacobian) 12%, transparent);
}
</style>
