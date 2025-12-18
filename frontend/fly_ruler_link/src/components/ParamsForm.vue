<script setup lang="ts">
import type { ParamSpec } from '../types/schema';

const props = defineProps<{
    definitions: Record<string, ParamSpec>;
    modelValue: Record<string, any>;
}>();

const emit = defineEmits<{
    (e: 'update:modelValue', value: Record<string, any>): void;
}>();

const updateParam = (key: string, value: any) => {
    const newValue = { ...props.modelValue, [key]: value };
    emit('update:modelValue', newValue);
};

const getType = (val: any): string => {
    if (typeof val === 'boolean') return 'boolean';
    if (typeof val === 'number') return 'number';
    return 'string'; // default to string/json
};

// Helper to format value for display in text input (for arrays/objects)
const formatValue = (val: any) => {
    if (typeof val === 'object') return JSON.stringify(val);
    return val;
}

// Helper to parse value from text input
const parseValue = (val: string, originalDefault: any) => {
    // If the original default was an object/array, try to parse the input as JSON
    if (typeof originalDefault === 'object') {
        try {
            return JSON.parse(val);
        } catch {
            // If parsing fails, maybe it's just a string? 
            // But if it was supposed to be an array, this might be bad.
            // For now, let's return the string and let validation handle it later if needed.
            return val;
        }
    }
    // If it was a number but came in as string (should be handled by type=number input, but just in case)
    if (typeof originalDefault === 'number') {
        const num = Number(val);
        return isNaN(num) ? val : num;
    }

    return val;
}
</script>

<template>
    <div class="flex flex-col gap-2 min-w-[150px]">
        <div v-for="(param, key) in definitions" :key="key" class="flex flex-col gap-1">
            <div class="flex items-center justify-between">
                <div class="flex items-center gap-1">
                    <label class="text-[10px] font-medium text-slate-600 select-none" :title="param.description">
                        {{ key }}
                    </label>
                    <span v-if="param.unit" class="text-[8px] text-slate-400">{{ param.unit }}</span>
                </div>
                <span v-if="param.description" class="text-[8px] text-slate-400 cursor-help"
                    :title="param.description">(?)</span>
            </div>

            <!-- Boolean -->
            <div v-if="getType(param.default) === 'boolean'" class="flex items-center h-5">
                <input type="checkbox" :checked="modelValue[key] ?? param.default"
                    @change="(e) => updateParam(key, (e.target as HTMLInputElement).checked)"
                    class="rounded border-slate-300 text-blue-600 focus:ring-blue-500 h-3.5 w-3.5 cursor-pointer" />
            </div>

            <!-- Number -->
            <input v-else-if="getType(param.default) === 'number'" type="number"
                :value="modelValue[key] ?? param.default"
                @input="(e) => updateParam(key, Number((e.target as HTMLInputElement).value))" step="any"
                class="text-[10px] px-1.5 py-1 border border-slate-300 rounded focus:outline-none focus:border-blue-500 w-full bg-slate-50" />

            <!-- String / Array / Object (JSON) -->
            <input v-else type="text" :value="formatValue(modelValue[key] ?? param.default)"
                @change="(e) => updateParam(key, parseValue((e.target as HTMLInputElement).value, param.default))"
                class="text-[10px] px-1.5 py-1 border border-slate-300 rounded focus:outline-none focus:border-blue-500 w-full bg-slate-50 font-mono" />



        </div>
    </div>
</template>
