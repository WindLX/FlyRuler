<script setup lang="ts">
import { onMounted } from 'vue';
import { VueFlow, useVueFlow } from '@vue-flow/core';
import { Background } from '@vue-flow/background';
import { Controls } from '@vue-flow/controls';
import Sidebar from './components/Sidebar.vue';
import GenericBlockNode from './components/nodes/GenericBlockNode.vue';
import { useEditorStore } from './stores/editorStore';
import { storeToRefs } from 'pinia';

const store = useEditorStore();
// 将 Pinia 的 state 映射给 Vue Flow
const { nodes, edges } = storeToRefs(store);
const { addNodes, onConnect, addEdges, removeEdges, project, vueFlowRef } = useVueFlow();

// 初始化
onMounted(() => {
  store.fetchCatalog();
});

// 处理连线
onConnect((params) => {
  // 确保一个输入只能连接一个输出 (移除旧的连接)
  const existingEdges = edges.value.filter(e =>
    e.target === params.target && e.targetHandle === params.targetHandle
  );

  if (existingEdges.length > 0) {
    removeEdges(existingEdges);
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
  // 实际项目中需要用 project() 函数将屏幕坐标转换为画布坐标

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
    const id = `${typeId}_${Date.now()}`;
    const newNode = {
      id: id,
      type: 'generic', // 使用我们下面注册的自定义类型
      position,
      data: {
        label: id,
        type_id: typeId,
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
  <div class="flex h-screen w-screen flex-row overflow-hidden">
    <!-- 侧边栏 -->
    <Sidebar />

    <!-- 画布区域 -->
    <div class="flex-1 relative" @drop="onDrop" @dragover="onDragOver">
      <!-- 顶部工具栏 -->
      <div class="absolute top-4 right-4 z-10 flex gap-2">
        <button @click="store.validateSystem()"
          class="bg-blue-600 text-white px-4 py-2 rounded shadow hover:bg-blue-700 transition">
          Validate System
        </button>
      </div>

      <!-- Vue Flow -->
      <VueFlow v-model:nodes="nodes" v-model:edges="edges" class="bg-gray-50">
        <!-- 注册自定义节点类型 -->
        <template #node-generic="props">
          <GenericBlockNode v-bind="props" />
        </template>

        <Background pattern-color="#aaa" :gap="20" />
        <Controls />
      </VueFlow>
    </div>
  </div>
</template>