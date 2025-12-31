<script setup lang="ts">
import { onMounted, nextTick } from 'vue';
import { VueFlow, useVueFlow } from '@vue-flow/core';
import { Background } from '@vue-flow/background';
import { Controls } from '@vue-flow/controls';
import ModelLeftSidebar from '../components/ModelLeftSidebar.vue';
import ModelRightSidebar from '../components/ModelRightSidebar.vue';
import GenericBlockNode from '../components/nodes/GenericBlockNode.vue';
import { useEditorStore } from '../stores/editorStore';
import { useUiStore } from '../stores/uiStore';
import { storeToRefs } from 'pinia';
import { v4 as uuidv4 } from 'uuid';

const store = useEditorStore();
const uiStore = useUiStore();
// 将 Pinia 的 state 映射给 Vue Flow
const { nodes, edges } = storeToRefs(store);
const { addNodes, onConnect, addEdges, removeEdges, project, vueFlowRef } = useVueFlow();

// 初始化
onMounted(async () => {
    await store.fetchCatalog();
});

// 处理连线
onConnect(async (params) => {
    const existingEdges = edges.value.filter(e =>
        e.target === params.target && e.targetHandle === params.targetHandle
    );

    if (existingEdges.length > 0) {
        removeEdges(existingEdges.map(e => e.id));
        await nextTick();
    }

    addEdges(params);
});

// 处理拖拽放置 (Drop)
const onDragOver = (event: DragEvent) => {
    event.preventDefault();
    if (event.dataTransfer) event.dataTransfer.dropEffect = 'move';
};

const onDrop = async (event: DragEvent) => {
    const typeId = event.dataTransfer?.getData('application/flyruler-block');
    if (!typeId) return;

    const blockMeta = store.catalog.find(b => b.type_id === typeId);
    if (!blockMeta) return;

    // 1. 获取位置
    // Get the bounding rectangle of the flow container
    const bounds = vueFlowRef.value?.getBoundingClientRect();

    // Calculate position relative to the flow container
    const position = project({
        x: event.clientX - (bounds?.left ?? 0),
        y: event.clientY - (bounds?.top ?? 0),
    });

    // 2. 配置处理 (简化版)
    let config = {};

    // 3. 获取 Block 定义 (端口形状)
    try {
        const definition = await store.fetchDefinition(typeId, config);

        // 4. 创建节点
        const id = `${typeId}_${uuidv4().slice(0, 8)}`;
        const newNode = {
            id: id,
            type: 'generic', // 使用我们下面注册的自定义类型
            position,
            data: {
                label: id,
                type_id: typeId,
                category: blockMeta.category,
                is_configless: blockMeta.is_configless,
                config_schema: blockMeta.config_schema,
                config,
                definition
            },
        };

        addNodes([newNode]);
    } catch (e) {
        alert("Failed to create block: " + e);
    }
};
</script>

<template>
    <div class="flex h-full w-full flex-row overflow-hidden">
        <!-- 侧边栏 -->
        <div :class="[
            'h-full flex-shrink-0 transition-all duration-300 ease-in-out overflow-hidden',
            uiStore.showLibrary ? 'w-64 opacity-100' : 'w-0 opacity-0'
        ]">
            <ModelLeftSidebar :catalog="store.catalog" class="w-64" />
        </div>

        <!-- 画布区域 -->
        <div class="flex-1 relative h-full" @drop="onDrop" @dragover="onDragOver">
            <!-- Vue Flow -->
            <VueFlow v-model:nodes="nodes" v-model:edges="edges" class="bg-gray-50 h-full">
                <!-- 注册自定义节点类型 -->
                <template #node-generic="props">
                    <GenericBlockNode v-bind="props" />
                </template>

                <Background pattern-color="#aaa" :gap="20" />
                <Controls />
            </VueFlow>
        </div>

        <!-- 右侧边栏 (预留) -->
        <div :class="[
            'h-full flex-shrink-0 transition-all duration-300 ease-in-out overflow-hidden',
            uiStore.showModelingConfig ? 'w-64 opacity-100' : 'w-0 opacity-0'
        ]">
            <ModelRightSidebar class="w-64" />
        </div>
    </div>
</template>