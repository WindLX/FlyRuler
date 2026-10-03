<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, shallowRef, useTemplateRef } from 'vue'
const props = defineProps<{ rows: { id: string; height: number }[] }>()
const host = useTemplateRef<HTMLElement>('host')
const top = shallowRef(0)
const viewport = shallowRef(600)
const layout = computed(() => {
  let offset = 0
  return props.rows.map((row, index) => {
    const y = offset
    offset += row.height
    return { row, index, y }
  })
})
const total = computed(() => props.rows.reduce((sum, row) => sum + row.height, 0))
const visible = computed(() =>
  layout.value.filter(
    (item) =>
      item.y + item.row.height >= top.value - 150 && item.y <= top.value + viewport.value + 150,
  ),
)
let observer: ResizeObserver | undefined
onMounted(() => {
  if (host.value) {
    observer = new ResizeObserver(([entry]) => {
      viewport.value = entry?.contentRect.height ?? 600
    })
    observer.observe(host.value)
  }
})
onBeforeUnmount(() => observer?.disconnect())
</script>
<template>
  <div ref="host" class="virtual-list" @scroll="top = ($event.target as HTMLElement).scrollTop">
    <div :style="{ height: `${total}px`, position: 'relative' }">
      <div
        v-for="item in visible"
        :key="item.row.id"
        :style="{
          position: 'absolute',
          top: `${item.y}px`,
          height: `${item.row.height}px`,
          width: '100%',
        }"
      >
        <slot :index="item.index" />
      </div>
    </div>
  </div>
</template>
