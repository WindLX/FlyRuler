<script setup lang="ts">
// 本文件职责：通用下拉选择，从默认插槽的 option 子节点解析选项。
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

/** 下拉选项的内部表示，由默认插槽中的 `option` 子节点解析而来。 */
type SelectOption = {
  value: string
  label: string
  disabled: boolean
}

/** 双向绑定的选中值（`v-model`），必填。 */
const modelValue = defineModel<string>({ required: true })

/**
 * 组件对外属性。
 *
 * @property label 可选的字段标签，显示在下拉框上方。
 */
const props = defineProps<{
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

function toggleOpen() {
  open.value = !open.value
}

function close() {
  open.value = false
}

function selectOption(option: SelectOption) {
  if (option.disabled) return
  modelValue.value = option.value
  close()
}

function onKeydown(event: KeyboardEvent) {
  if (event.key === 'Escape') close()
}

function onDocumentPointerDown(event: MouseEvent) {
  if (!rootRef.value) return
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

function flattenText(children: VNode['children']): string {
  if (typeof children === 'string') return children
  if (typeof children === 'number') return String(children)
  if (!Array.isArray(children)) return ''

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

    <div v-if="open" class="base-select-menu" role="listbox">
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
