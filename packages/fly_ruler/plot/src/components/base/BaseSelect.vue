<script setup lang="ts">
/**
 * 基础下拉选择：把默认插槽里的 `<option>` 解析成选项列表，自绘触发器与弹层，
 * 支持点击外部或 `Escape` 关闭。
 */
import { ChevronDown } from 'lucide-vue-next'
import {
  computed,
  onBeforeUnmount,
  onMounted,
  ref,
  useSlots,
  type VNode,
  type VNodeArrayChildren,
} from 'vue'

/** 从插槽 `<option>` 中解析出的选项。 */
type SelectOption = {
  /** 选项值。 */
  value: string
  /** 展示文案。 */
  label: string
  /** 是否禁止选择。 */
  disabled: boolean
}

/** 双向绑定的选中值（`v-model`）。 */
const modelValue = defineModel<string>({ required: true })

const props = defineProps<{
  /** 触发器上方的标签文案，省略则不渲染。 */
  label?: string
}>()

const slots = useSlots()
const rootRef = ref<HTMLElement | null>(null)
const open = ref(false)

const options = computed<SelectOption[]>(() => extractOptions(slots.default?.() ?? []))
const selectedOption = computed(
  () =>
    options.value.find((option) => option.value === modelValue.value) ?? options.value[0] ?? null,
)

/** 切换弹层开合。 */
function toggleOpen() {
  open.value = !open.value
}

/** 关闭弹层。 */
function close() {
  open.value = false
}

/**
 * 选中某个选项并关闭弹层。
 *
 * @param option 目标选项；`disabled` 为真时直接忽略。
 */
function selectOption(option: SelectOption) {
  if (option.disabled) {
    return
  }

  modelValue.value = option.value
  close()
}

/** `Escape` 键关闭弹层。 */
function onKeydown(event: KeyboardEvent) {
  if (event.key === 'Escape') {
    close()
  }
}

/** 点击组件外部时关闭弹层。 */
function onDocumentPointerDown(event: MouseEvent) {
  if (!rootRef.value) {
    return
  }

  const target = event.target
  if (target instanceof Node && !rootRef.value.contains(target)) {
    close()
  }
}

onMounted(() => {
  document.addEventListener('mousedown', onDocumentPointerDown)
  window.addEventListener('keydown', onKeydown)
})

onBeforeUnmount(() => {
  document.removeEventListener('mousedown', onDocumentPointerDown)
  window.removeEventListener('keydown', onKeydown)
})

/**
 * 递归遍历插槽 VNode，把原生 `option` 节点收集为选项列表。
 *
 * @param children 插槽子节点。
 * @returns 解析出的选项数组。
 */
function extractOptions(children: VNodeArrayChildren): SelectOption[] {
  const output: SelectOption[] = []

  for (const child of children) {
    if (Array.isArray(child)) {
      output.push(...extractOptions(child))
      continue
    }

    if (
      !child ||
      typeof child === 'string' ||
      typeof child === 'number' ||
      typeof child === 'boolean'
    ) {
      continue
    }

    const vnode = child as VNode

    if (vnode.type === 'option') {
      const props = (vnode.props ?? {}) as {
        value?: string | number
        disabled?: boolean
      }
      output.push({
        value: String(props.value ?? ''),
        label: flattenText(vnode.children).trim(),
        disabled: Boolean(props.disabled),
      })
      continue
    }

    if (Array.isArray(vnode.children)) {
      output.push(...extractOptions(vnode.children))
    }
  }

  return output
}

/** 递归拼接 VNode 子节点中的纯文本，作为选项展示文案。 */
function flattenText(children: VNode['children']): string {
  if (typeof children === 'string') {
    return children
  }

  if (typeof children === 'number') {
    return String(children)
  }

  if (!Array.isArray(children)) {
    return ''
  }

  return children
    .map((child) => {
      if (typeof child === 'string' || typeof child === 'number') {
        return String(child)
      }
      if (child && typeof child === 'object' && 'children' in child) {
        return flattenText((child as VNode).children)
      }
      return ''
    })
    .join('')
}
</script>

<template>
  <label ref="rootRef" class="base-select">
    <span v-if="props.label" class="tool-label">{{ props.label }}</span>

    <button
      type="button"
      class="base-select-trigger"
      :aria-expanded="open"
      :title="selectedOption?.label ?? ''"
      @click="toggleOpen"
    >
      <span class="base-select-value">{{ selectedOption?.label ?? '' }}</span>
      <ChevronDown class="base-select-chevron" :class="{ 'base-select-chevron-open': open }" />
    </button>

    <div v-if="open" class="base-select-menu scrollbar-thin" role="listbox">
      <button
        v-for="option in options"
        :key="option.value"
        type="button"
        class="base-select-item"
        :class="{
          'base-select-item-selected': option.value === modelValue,
          'base-select-item-disabled': option.disabled,
        }"
        :disabled="option.disabled"
        @click="selectOption(option)"
      >
        <span class="base-select-item-label">{{ option.label }}</span>
      </button>
    </div>
  </label>
</template>
