<script setup lang="ts">
import { onUnmounted } from 'vue'

const { side, value, min, max, label } = defineProps<{
  side: 'left' | 'right'
  value: number
  min: number
  max: number
  label: string
}>()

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
