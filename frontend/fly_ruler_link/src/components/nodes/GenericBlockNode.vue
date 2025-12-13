<script setup lang="ts">
import { computed } from 'vue';
import { Handle, Position, type NodeProps } from '@vue-flow/core';
import type { BlockNodeData } from '../../types/schema';

// Vue Flow 会自动注入 props
const props = defineProps<NodeProps<BlockNodeData>>();

// 提取定义
const definition = computed(() => props.data.definition);
const inputs = computed(() => Object.values(definition.value?.inputs || {}));
const outputs = computed(() => Object.values(definition.value?.outputs || {}));

// 简单的样式映射，不同类型的 Block 给不同的颜色
const blockColor = computed(() => {
    if (props.data.type_id.startsWith('__System')) return 'border-blue-500 bg-blue-50';
    return 'border-gray-800 bg-white';
});
</script>

<template>
    <div class="relative min-w-[100px] min-h-[60px] border-2 rounded shadow-md flex flex-col items-center justify-center px-2 py-2"
        :class="blockColor">
        <!-- Block Title -->
        <div class="font-bold text-xs text-center select-none">{{ data.label }}</div>

        <!-- Subtitle (Type) -->
        <div class="text-[8px] text-gray-500 text-center">{{ data.type_id }}</div>

        <!-- 动态渲染输入端口 (左侧) -->
        <div class="absolute top-0 bottom-0 left-0 flex flex-col justify-around py-2">
            <div v-for="port in inputs" :key="port.name" class="relative group">
                <!-- Handle 组件是连接点 -->
                <Handle :id="port.name" type="target" :position="Position.Left"
                    class="!w-3 !h-3 !bg-blue-500 !border-white hover:!bg-blue-600" />
                <!-- 悬停显示端口名和形状 -->
                <span
                    class="absolute left-[-5px] top-[-15px] text-[9px] bg-black text-white px-1 rounded opacity-0 group-hover:opacity-100 transition whitespace-nowrap pointer-events-none transform -translate-x-full">
                    {{ port.name }} {{ JSON.stringify(port.shape) }}
                </span>
            </div>
        </div>

        <!-- 动态渲染输出端口 (右侧) -->
        <div class="absolute top-0 bottom-0 right-0 flex flex-col justify-around py-2">
            <div v-for="port in outputs" :key="port.name" class="relative group">
                <Handle :id="port.name" type="source" :position="Position.Right"
                    class="!w-3 !h-3 !bg-green-500 !border-white hover:!bg-green-600" />
                <span
                    class="absolute right-[-5px] top-[-15px] text-[9px] bg-black text-white px-1 rounded opacity-0 group-hover:opacity-100 transition whitespace-nowrap pointer-events-none transform translate-x-full">
                    {{ port.name }} {{ JSON.stringify(port.shape) }}
                </span>
            </div>
        </div>
    </div>
</template>

<style scoped>
/* 覆盖 Vue Flow Handle 默认位置，使其由 flex 布局控制 */
.vue-flow__handle {
    position: static;
    transform: none;
}
</style>