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
// 必须将 Pinia 的 state 映射给 Vue Flow
const { nodes, edges } = storeToRefs(store);
const { addNodes, onConnect, addEdges } = useVueFlow();

// 初始化
onMounted(() => {
  store.fetchCatalog();
});

// 处理连线
onConnect((params) => {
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
  const position = { x: event.clientX - 280, y: event.clientY - 20 };

  // 2. 配置处理 (简化版)
  let config = {};
  if (!blockMeta.is_configless) {
    // TODO: 这里应该弹出一个 Modal，基于 blockMeta.config_schema 生成表单
    // 为了演示，我们先用 prompt 模拟参数输入
    // 假设是 SimpleActuator，需要 adim
    if (typeId === 'SimpleActuator') {
      const val = prompt("Enter adim (Dimension):", "1");
      config = { adim: parseInt(val || "1"), is_trim: false };
    } else {
      // 其他带配置的块，这里暂且传空或默认值
      // 实际应弹窗
      console.warn("Config modal not implemented yet");
    }
  }

  // 3. 获取 Block 定义 (端口形状)
  try {
    const definition = await store.fetchDefinition(typeId, config);

    // 4. 创建节点
    const newNode = {
      id: `${typeId}_${Date.now()}`,
      type: 'generic', // 使用我们下面注册的自定义类型
      position,
      data: {
        label: typeId,
        type_id: typeId,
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