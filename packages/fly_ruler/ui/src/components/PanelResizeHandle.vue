<script setup lang="ts">
// 本文件职责：左右面板的拖拽分隔条，按指针位移换算宽度并夹取到允许区间。
import { onUnmounted } from 'vue'

/**
 * 组件对外属性。
 *
 * @property side 面板位于画布哪一侧，决定拖动方向。
 * @property value 当前面板宽度（像素）。
 * @property min 允许的最小宽度（像素）。
 * @property max 允许的最大宽度（像素）。
 * @property label 无障碍标签。
 */
const { side, value, min, max, label } = defineProps<{
  side: 'left' | 'right'
  value: number
  min: number
  max: number
  label: string
}>()

/**
 * 组件对外事件。
 *
 * @event resize 拖动过程中持续触发，载荷为已夹取并取整的新宽度。
 * @event resizeEnd 拖动结束时触发一次，载荷为最终宽度。
 */
const emit = defineEmits<{
  resize: [value: number]
  resizeEnd: [value: number]
}>()

let dragging = false
let startX = 0
let startValue = 0

function clamp(valueToClamp: number): number {
  return Math.min(max, Math.max(min, Math.round(valueToClamp)))
}

function valueAt(clientX: number): number {
  const delta = side === 'left' ? clientX - startX : startX - clientX
  return clamp(startValue + delta)
}

function finishResize(nextValue: number) {
  if (!dragging) return
  dragging = false
  document.body.classList.remove('panel-resizing')
  emit('resizeEnd', nextValue)
}

function onPointerDown(event: PointerEvent) {
  dragging = true
  startX = event.clientX
  startValue = value
  document.body.classList.add('panel-resizing')
  if (event.currentTarget instanceof HTMLElement) {
    event.currentTarget.setPointerCapture(event.pointerId)
  }
}

function onPointerMove(event: PointerEvent) {
  if (!dragging) return
  emit('resize', valueAt(event.clientX))
}

function onPointerUp(event: PointerEvent) {
  finishResize(valueAt(event.clientX))
}

function onKeyDown(event: KeyboardEvent) {
  const step = event.shiftKey ? 32 : 8
  let nextValue: number | null = null
  if (event.key === 'Home') nextValue = min
  if (event.key === 'End') nextValue = max
  if (event.key === 'ArrowLeft') nextValue = value + (side === 'right' ? step : -step)
  if (event.key === 'ArrowRight') nextValue = value + (side === 'left' ? step : -step)
  if (nextValue === null) return

  event.preventDefault()
  const clampedValue = clamp(nextValue)
  emit('resize', clampedValue)
  emit('resizeEnd', clampedValue)
}

onUnmounted(() => {
  document.body.classList.remove('panel-resizing')
})
</script>

<template>
  <button
    type="button"
    role="separator"
    aria-orientation="vertical"
    :aria-label="label"
    :aria-valuemin="min"
    :aria-valuemax="max"
    :aria-valuenow="value"
    class="group relative z-20 w-1.5 shrink-0 cursor-col-resize touch-none rounded-sm focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-(--accent)"
    @pointerdown="onPointerDown"
    @pointermove="onPointerMove"
    @pointerup="onPointerUp"
    @pointercancel="finishResize(value)"
    @keydown="onKeyDown"
  >
    <span
      class="absolute inset-y-2 left-1/2 w-px -translate-x-1/2 rounded-full bg-(--border-strong) transition-colors group-hover:bg-(--accent) group-focus-visible:bg-(--accent)"
    />
  </button>
</template>
