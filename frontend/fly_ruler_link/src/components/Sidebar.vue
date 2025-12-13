<script setup lang="ts">
import { useEditorStore } from '../stores/editorStore';

const store = useEditorStore();

// 开始拖拽时，传输 type_id
const onDragStart = (event: DragEvent, typeId: string) => {
    if (event.dataTransfer) {
        event.dataTransfer.setData('application/flyruler-block', typeId);
        event.dataTransfer.effectAllowed = 'move';
    }
};
</script>

<template>
    <div class="w-64 border-r bg-gray-50 h-full flex flex-col">
        <div class="p-4 border-b font-bold bg-white">Block Library</div>

        <div class="flex-1 overflow-y-auto p-2">
            <!-- 分组渲染可以稍后做，这里先列表 -->
            <div v-for="block in store.catalog" :key="block.type_id"
                class="mb-2 p-2 bg-white border rounded cursor-grab hover:bg-blue-50 shadow-sm transition"
                :draggable="true" @dragstart="(e) => onDragStart(e, block.type_id)">
                <div class="font-bold text-sm">{{ block.type_id }}</div>
                <div class="text-xs text-gray-500">{{ block.doc || 'No description' }}</div>
                <div class="mt-1 text-[10px] px-1 py-0.5 bg-gray-200 inline-block rounded">
                    {{ block.category }}
                </div>
            </div>
        </div>
    </div>
</template>