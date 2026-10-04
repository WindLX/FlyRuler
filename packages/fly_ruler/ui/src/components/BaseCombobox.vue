<script setup lang="ts">
// 本文件职责：通用可搜索输入框，边输入边给候选，支持键盘与鼠标选择的组合框。
import { computed, ref, useId } from 'vue'

/** 候选项的提交值、展示文本与可选次要说明。 */
interface ComboboxOption {
  /** 候选项的提交值。 */
  value: string
  /** 展示文本。 */
  label: string
  /** 可选的次要说明，例如层级或完整路径。 */
  hint?: string
}

/**
 * 组件对外属性。
 *
 * @property modelValue 双向绑定的输入文本。
 * @property options 候选列表，过滤由调用方完成，组件只截取前 `maxSuggestions` 条。
 * @property placeholder 输入框占位文本。
 * @property inputId 输入框 id；为空时用 `useId()` 生成，并与下拉 id 关联。
 * @property ariaLabel 输入框的无障碍标签。
 * @property invalid 输入非法时给输入框加错误描边。
 * @property maxSuggestions 下拉最多展示多少条候选，默认 8。
 * @property disabled 是否禁用输入。
 */
const props = withDefaults(
  defineProps<{
    modelValue: string
    options: ComboboxOption[]
    placeholder?: string
    inputId?: string
    ariaLabel?: string
    /** 输入非法时给输入框加错误描边。 */
    invalid?: boolean
    /** 下拉最多展示多少条候选，默认 8。 */
    maxSuggestions?: number
    /** 是否禁用输入。 */
    disabled?: boolean
  }>(),
  {
    placeholder: undefined,
    inputId: undefined,
    ariaLabel: undefined,
    maxSuggestions: 8,
  },
)

/**
 * 组件对外事件。
 *
 * @event update:modelValue 输入文本变化，携带输入框里的原始文本。
 * @event select 选中候选项，携带候选项的提交值。
 * @event submit 提交当前原始文本（无高亮项时按 Enter）。
 */
const emit = defineEmits<{
  (e: 'update:modelValue', value: string): void
  (e: 'select', value: string): void
  (e: 'submit', value: string): void
}>()

const rootRef = ref<HTMLElement | null>(null)
const generatedId = useId()
/** 输入框最终 id：调用方留空时回退到 `useId()`，保证输入框与下拉成对且唯一。 */
const resolvedInputId = computed(() => props.inputId || generatedId)
const listboxId = computed(() => `${resolvedInputId.value}-listbox`)

const open = ref(false)
const activeIndex = ref(-1)
/** 最后一次 select/submit 的值，Escape 时把输入恢复到这里。 */
const lastCommitted = ref(props.modelValue)

const visibleOptions = computed(() => props.options.slice(0, props.maxSuggestions))
const showList = computed(() => open.value && visibleOptions.value.length > 0)
const activeOption = computed(() =>
  showList.value ? visibleOptions.value[activeIndex.value] : undefined,
)
const activeOptionId = computed(() =>
  showList.value && activeIndex.value >= 0 ? optionId(activeIndex.value) : undefined,
)

const inputClasses = computed(() => [
  'h-6 w-full rounded border bg-(--card-bg) px-2 text-[11px] placeholder:text-(--text-muted) focus-visible:outline-2 focus-visible:outline-(--accent) disabled:cursor-not-allowed disabled:text-(--text-disabled)',
  props.invalid
    ? 'border-(--danger) text-(--danger)'
    : 'border-(--border-color) text-(--text-primary)',
])

function optionId(index: number): string {
  return `${listboxId.value}-option-${index}`
}

function optionClasses(index: number): string {
  return index === activeIndex.value
    ? 'bg-(--accent-soft) text-(--accent)'
    : 'text-(--text-primary) hover:bg-(--panel-muted)'
}

function hintClasses(index: number): string {
  return index === activeIndex.value ? 'text-(--accent)' : 'text-(--text-muted)'
}

function closeList() {
  open.value = false
  activeIndex.value = -1
}

function selectOption(option: ComboboxOption) {
  closeList()
  lastCommitted.value = option.value
  emit('update:modelValue', option.value)
  emit('select', option.value)
}

function submitCurrent() {
  const value = props.modelValue
  closeList()
  lastCommitted.value = value
  emit('submit', value)
}

function moveActive(step: number) {
  const total = visibleOptions.value.length
  if (total === 0) return
  open.value = true
  const current = activeIndex.value
  activeIndex.value = current < 0 ? (step > 0 ? 0 : total - 1) : (current + step + total) % total
}

function onInput(event: Event) {
  const target = event.target
  if (!(target instanceof HTMLInputElement)) return
  emit('update:modelValue', target.value)
  if (visibleOptions.value.length > 0) {
    open.value = true
    activeIndex.value = -1
  } else {
    closeList()
  }
}

function onFocus() {
  if (visibleOptions.value.length > 0) {
    open.value = true
    activeIndex.value = -1
  }
}

function onFocusOut(event: FocusEvent) {
  const next = event.relatedTarget
  if (next instanceof Node && rootRef.value?.contains(next)) return
  closeList()
}

function onOptionHover(index: number) {
  activeIndex.value = index
}

function onKeydown(event: KeyboardEvent) {
  if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
    if (visibleOptions.value.length === 0) return
    event.preventDefault()
    moveActive(event.key === 'ArrowDown' ? 1 : -1)
    return
  }

  if (event.key === 'Enter') {
    event.preventDefault()
    const option = activeOption.value
    if (option) {
      selectOption(option)
    } else {
      submitCurrent()
    }
    return
  }

  if (event.key === 'Escape') {
    closeList()
    if (props.modelValue !== lastCommitted.value) {
      emit('update:modelValue', lastCommitted.value)
    }
    return
  }

  if (event.key === 'Tab') {
    closeList()
  }
}
</script>

<template>
  <div ref="rootRef" class="relative" @focusout="onFocusOut">
    <input
      :id="resolvedInputId"
      type="text"
      role="combobox"
      :class="inputClasses"
      :value="modelValue"
      :placeholder="placeholder"
      :disabled="disabled"
      autocomplete="off"
      spellcheck="false"
      :aria-label="ariaLabel"
      :aria-expanded="showList"
      :aria-controls="listboxId"
      aria-autocomplete="list"
      :aria-activedescendant="activeOptionId"
      :aria-invalid="invalid ? 'true' : undefined"
      @input="onInput"
      @focus="onFocus"
      @keydown="onKeydown"
    />

    <div
      v-if="showList"
      :id="listboxId"
      role="listbox"
      class="absolute top-full left-0 z-50 mt-1 w-full min-w-40 overflow-y-auto rounded border border-(--border-color) bg-(--card-bg) py-1 shadow-(--shadow-soft)"
    >
      <div
        v-for="(option, index) in visibleOptions"
        :id="optionId(index)"
        :key="option.value"
        role="option"
        :aria-selected="index === activeIndex"
        class="cursor-pointer px-2 py-1 text-[11px]"
        :class="optionClasses(index)"
        @mouseenter="onOptionHover(index)"
        @mousedown.prevent
        @click="selectOption(option)"
      >
        <span class="block truncate">{{ option.label }}</span>
        <span v-if="option.hint" class="block truncate" :class="hintClasses(index)">
          {{ option.hint }}
        </span>
      </div>
    </div>
  </div>
</template>
