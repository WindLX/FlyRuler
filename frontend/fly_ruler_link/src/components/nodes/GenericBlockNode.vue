<script setup lang="ts">
import { computed, ref, watch, nextTick } from 'vue';
import { Handle, Position, type NodeProps, useVueFlow } from '@vue-flow/core';
import type { BlockNodeData } from '../../types/schema';
import { useEditorStore } from '../../stores/editorStore';

import SchemaForm from '../SchemaForm.vue';
import ParamsForm from '../ParamsForm.vue';

// Vue Flow 会自动注入 props
const props = defineProps<NodeProps<BlockNodeData>>();
const { edges, removeEdges } = useVueFlow();

const store = useEditorStore();

// 提取定义
const config_schema = computed(() => props.data.config_schema);
const definition = computed(() => props.data.definition);
const inputs = computed(() => Object.values(definition.value?.inputs || {}));
const outputs = computed(() => Object.values(definition.value?.outputs || {}));

const headerColor = computed(() => {
    if (props.data.type_id.startsWith('System')) return 'bg-blue-100 border-blue-200';
    return 'bg-slate-100 border-slate-200';
});

const isFocused = computed(() => props.selected || isEditingLabel.value);

// 1. Label Editing
const isEditingLabel = ref(false);
const labelInputRef = ref<HTMLInputElement | null>(null);

const startEditingLabel = async () => {
    isEditingLabel.value = true;
    await nextTick();
    labelInputRef.value?.focus();
};

const finishEditingLabel = () => {
    isEditingLabel.value = false;
};

// 2. Watch Config Changes
watch(() => props.data.config, async (newConfig) => {
    if (!newConfig) return;
    try {
        const newDef = await store.fetchDefinition(props.data.type_id, newConfig);

        // Clean up invalid edges
        const validInputs = new Set(Object.keys(newDef.inputs || {}));
        const validOutputs = new Set(Object.keys(newDef.outputs || {}));

        const invalidEdges = edges.value.filter(edge => {
            if (edge.source === props.id) {
                return !validOutputs.has(edge.sourceHandle || '');
            }
            if (edge.target === props.id) {
                return !validInputs.has(edge.targetHandle || '');
            }
            return false;
        });

        if (invalidEdges.length > 0) {
            removeEdges(invalidEdges);
        }
        props.data.definition = newDef;
    } catch (e) {
        console.error("Failed to update definition", e);
    }
}, { deep: true });
</script>

<template>
    <div :class="[
        'min-w-[120px] bg-white border rounded shadow-sm flex flex-col overflow-visible transition-all duration-200',
        isFocused ? 'border-blue-500 ring-2 ring-blue-200 shadow-md' : 'border-slate-300'
    ]">
        <!-- Header -->
        <div class="px-2 py-1 border-b rounded-t" :class="headerColor">
            <div v-if="!isEditingLabel" class="font-bold text-xs text-slate-700 select-none cursor-text"
                @dblclick="startEditingLabel">
                {{ data.label }}
            </div>
            <input v-else ref="labelInputRef" v-model="data.label" @blur="finishEditingLabel"
                @keydown.enter="finishEditingLabel"
                class="font-bold text-xs text-slate-700 w-full border-none outline-blue-500 p-0 m-0 nodrag" />
            <div class="text-[8px] text-slate-400 truncate select-none">{{ data.type_id }}</div>
        </div>

        <!-- Body -->
        <div class="flex flex-row justify-between p-2 gap-4 relative">
            <!-- Inputs -->
            <div class="flex flex-col gap-2 min-w-[20px]">
                <div v-for="port in inputs" :key="port.name" class="relative flex items-center h-4"
                    :title="`${port.name} ${JSON.stringify(port.shape)}`">
                    <Handle :id="port.name" type="target" :position="Position.Left"
                        class="!w-2.5 !h-2.5 !bg-slate-400 !border-2 !border-white hover:!bg-blue-500 transition-colors !left-[-8px]" />
                    <span class="text-[10px] text-slate-600 select-none truncate max-w-[60px]">{{ port.name }}</span>
                    <span class="text-[8px] text-slate-400 ml-auto select-none">{{ JSON.stringify(port.shape) }}</span>
                </div>
            </div>

            <!-- Content -->
            <div class="flex flex-col gap-2 flex-1 min-w-[150px]">
                <!-- Config Section -->
                <div v-if="config_schema" class="flex flex-col gap-1">
                    <div
                        class="text-[9px] font-bold text-slate-400 uppercase tracking-wider border-b border-slate-100 pb-0.5 mb-1">
                        Configuration
                    </div>
                    <div class="nodrag cursor-auto">
                        <SchemaForm :schema="config_schema" :modelValue="data.config || {}"
                            @update:modelValue="(val) => { data.config = val }" />
                    </div>
                </div>

                <!-- Params Section -->
                <div v-if="definition?.params && Object.keys(definition.params).length > 0"
                    class="flex flex-col gap-1 mt-1">
                    <div
                        class="text-[9px] font-bold text-slate-400 uppercase tracking-wider border-b border-slate-100 pb-0.5 mb-1">
                        Parameters
                    </div>
                    <div class="nodrag cursor-auto">
                        <ParamsForm :definitions="definition.params" :modelValue="data.params || {}"
                            @update:modelValue="(val) => { data.params = val }" />
                    </div>
                </div>
            </div>


            <!-- Outputs -->
            <div class="flex flex-col gap-2 items-end min-w-[20px]">
                <div v-for="port in outputs" :key="port.name" class="relative flex items-center h-4 justify-end"
                    :title="`${port.name} ${JSON.stringify(port.shape)}`">
                    <span class="text-[10px] text-slate-600 select-none truncate max-w-[60px]">{{ port.name }}</span>
                    <span class="text-[8px] text-slate-400 ml-1 select-none">{{ JSON.stringify(port.shape) }}</span>
                    <Handle :id="port.name" type="source" :position="Position.Right"
                        class="!w-2.5 !h-2.5 !bg-slate-400 !border-2 !border-white hover:!bg-green-500 transition-colors !right-[-8px]" />
                </div>
            </div>
        </div>
    </div>
</template>

<style scoped></style>