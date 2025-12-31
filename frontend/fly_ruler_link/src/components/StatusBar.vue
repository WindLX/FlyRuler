<script setup lang="ts">
import { useEditorStore } from '../stores/editorStore';
import { useUiStore } from '../stores/uiStore';

const store = useEditorStore();
const uiStore = useUiStore();
</script>

<template>
    <div class="h-6 bg-blue-700 text-white flex items-center px-2 text-[10px] select-none justify-between">
        <div class="flex gap-4">
            <span>Ready</span>
            <span>View: {{ uiStore.currentView }}</span>
        </div>
        <div class="flex gap-4">
            <span>Nodes: {{ store.nodes.length }}</span>
            <span>Edges: {{ store.edges.length }}</span>
            <span>FlyRuler v0.1.0</span>
        </div>
    </div>
</template>
