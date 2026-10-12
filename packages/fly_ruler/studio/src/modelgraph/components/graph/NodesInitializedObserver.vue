<script setup lang="ts">
import { watch } from 'vue'
import { useNodesInitialized } from '@vue-flow/core'

const emit = defineEmits<{ update: [initialized: boolean] }>()
const initialized = useNodesInitialized({ includeHiddenNodes: false })
watch(initialized, (value) => emit('update', value), { immediate: true })
</script>

<template><span class="nodes-initialized-observer" aria-hidden="true" /></template>

<style scoped>
.nodes-initialized-observer {
  display: none;
}
</style>
