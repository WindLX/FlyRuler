<script setup lang="ts">
/**
 * 变量树：把数据源卡的列名渲染成「类别 → 变量 → 分量」三级可点击列表。
 *
 * 组件本身不关心「加入哪张图表」，点击叶子或类别右侧的加入按钮只抛出列名，
 * 由数据源面板统一决定目标图表、批次与提示文案。
 */
import { Plus } from 'lucide-vue-next'

import { BaseButton } from '@ui'
import { translate } from '@/i18n'
import type { ArtifactStatus } from '@/types'
import type { CategoryGroup, VariableGroup, VariableLeaf } from '@/utils/variableTree'

const props = defineProps<{
  /** 由列名推导出的变量树。 */
  tree: CategoryGroup[]
  /** 已出现在任一图表上的列名集合，用于高亮。 */
  selectedColumns: Set<string>
  /** 列到模型端口的关联状态查询函数；缺省时全部按未关联渲染。 */
  confidenceOf?: (column: string) => ArtifactStatus
  /** 列匹配到的端口短名查询函数；缺省时不显示端口标签。 */
  portLabelOf?: (column: string) => string
}>()

const emit = defineEmits<{
  /** 请求把若干列加入当前选中的图表。 */
  add: [columns: string[]]
}>()

/** 类别名到 i18n 键的映射；未收录的自定义类别直接显示原名。 */
const CATEGORY_KEYS: Record<string, boolean> = {
  x: true,
  xd: true,
  y: true,
  u: true,
  p: true,
  effect: true,
}

/**
 * 取类别的展示标签。
 *
 * @param category 类别名，取自列名冒号前的片段。
 * @returns 已知类别返回中文标签，自定义类别返回原名。
 */
function categoryLabel(category: string): string {
  return CATEGORY_KEYS[category] ? translate(`sourceLibrary.category.${category}`) : category
}

/**
 * 取叶子的展示名。
 *
 * @param group 叶子所属变量。
 * @param leaf 目标叶子。
 * @returns 标量变量返回变量名，多分量变量返回变量名加下标。
 */
function leafLabel(group: VariableGroup, leaf: VariableLeaf): string {
  return leaf.index === undefined ? group.name : `${group.name}[${leaf.index}]`
}

/**
 * 判断某列是否已出现在图表上。
 *
 * @param column 完整列名。
 * @returns 已加入时返回 true。
 */
function isSelected(column: string): boolean {
  return props.selectedColumns.has(column)
}

/**
 * 取某列的关联状态。
 *
 * @param column 完整列名。
 * @returns 关联状态；未配置查询函数时按未关联处理。
 */
function resolveConfidence(column: string): ArtifactStatus {
  return props.confidenceOf?.(column) ?? 'unlinked'
}

/**
 * 取某列匹配到的端口短名。
 *
 * @param column 完整列名。
 * @returns 端口短名；未匹配或未配置查询函数时为空串。
 */
function resolvePortLabel(column: string): string {
  return props.portLabelOf?.(column) ?? ''
}

/**
 * 关联状态对应的文字颜色类。
 *
 * @param status 关联状态。
 * @returns Tailwind 颜色类。
 */
function confidenceClass(status: ArtifactStatus): string {
  if (status === 'exact') return 'text-(--accent)'
  if (status === 'inferred') return 'text-(--warning)'
  return 'text-(--text-disabled)'
}

/**
 * 请求把整个类别下的全部列加入图表。
 *
 * @param category 目标类别分组。
 */
function addCategory(category: CategoryGroup): void {
  emit(
    'add',
    category.groups.flatMap((group) => group.leaves.map((leaf) => leaf.column)),
  )
}

/**
 * 请求把单个列加入图表。
 *
 * @param column 完整列名。
 */
function addLeaf(column: string): void {
  emit('add', [column])
}
</script>

<template>
  <div class="flex flex-col gap-1.5">
    <section v-for="category in props.tree" :key="category.category" class="flex flex-col">
      <header class="flex items-center gap-1.5 px-1 py-0.5">
        <span class="tool-label">{{ categoryLabel(category.category) }}</span>
        <span class="mono text-[10px] text-(--text-disabled)">{{ category.columnCount }}</span>
        <BaseButton
          class="ml-auto"
          size="xs"
          tone="ghost"
          icon-only
          data-testid="variable-category-add"
          :title="translate('sourceLibrary.addGroupToChart')"
          @click="addCategory(category)"
        >
          <Plus :size="12" />
        </BaseButton>
      </header>

      <ul class="flex flex-col">
        <li v-for="group in category.groups" :key="`${category.category}:${group.name}`">
          <button
            v-if="group.leaves.length === 1 && group.leaves[0]"
            type="button"
            data-testid="variable-leaf"
            :data-column="group.leaves[0].column"
            class="flex w-full items-center gap-1.5 rounded px-1.5 py-0.5 text-left text-[11px] transition-colors"
            :class="
              isSelected(group.leaves[0].column)
                ? 'bg-(--accent-soft) text-(--accent)'
                : 'text-(--text-secondary) hover:bg-(--card-bg-soft) hover:text-(--text-primary)'
            "
            :title="translate('sourceLibrary.addToChart')"
            @click="addLeaf(group.leaves[0].column)"
          >
            <span class="flex-1 wrap-anywhere">{{ group.name }}</span>
            <span
              v-if="resolvePortLabel(group.leaves[0].column)"
              class="mono max-w-28 truncate text-[10px]"
              :class="confidenceClass(resolveConfidence(group.leaves[0].column))"
              >{{ resolvePortLabel(group.leaves[0].column) }}</span
            >
          </button>

          <template v-else>
            <div
              class="flex items-center gap-1.5 px-1.5 py-0.5 text-[11px] text-(--text-secondary)"
            >
              <span class="flex-1 font-medium wrap-anywhere">{{ group.name }}</span>
            </div>
            <button
              v-for="leaf in group.leaves"
              :key="leaf.column"
              type="button"
              data-testid="variable-leaf"
              :data-column="leaf.column"
              class="flex w-full items-center gap-1.5 rounded py-0.5 pr-1.5 pl-4 text-left text-[11px] transition-colors"
              :class="
                isSelected(leaf.column)
                  ? 'bg-(--accent-soft) text-(--accent)'
                  : 'text-(--text-muted) hover:bg-(--card-bg-soft) hover:text-(--text-primary)'
              "
              :title="translate('sourceLibrary.addToChart')"
              @click="addLeaf(leaf.column)"
            >
              <span class="mono flex-1">{{ leafLabel(group, leaf) }}</span>
              <span
                v-if="resolvePortLabel(leaf.column)"
                class="mono max-w-28 truncate text-[10px]"
                :class="confidenceClass(resolveConfidence(leaf.column))"
                >{{ resolvePortLabel(leaf.column) }}</span
              >
            </button>
          </template>
        </li>
      </ul>
    </section>
  </div>
</template>
