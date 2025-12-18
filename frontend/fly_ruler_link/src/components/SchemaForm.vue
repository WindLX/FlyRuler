<script setup lang="ts">
import { computed } from 'vue';

const props = defineProps<{
    schema: any;
    modelValue: Record<string, any>;
}>();

console.log("SchemaForm props.schema:", props.schema);

const emit = defineEmits<{
    (e: 'update:modelValue', value: Record<string, any>): void;
}>();

const properties = computed(() => {
    if (!props.schema || !props.schema.properties) return {};
    return props.schema.properties;
});

const updateField = (key: number, value: any) => {
    const newValue = { ...props.modelValue, [key]: value };
    emit('update:modelValue', newValue);
};

const getMinValue = (prop: any) => {
    if (prop.type === 'integer') {
        if (typeof prop.exclusiveMinimum === 'number') return prop.exclusiveMinimum + 1;
        if (typeof prop.minimum === 'number') return prop.minimum;
    } else {
        // number
        if (typeof prop.minimum === 'number') return prop.minimum;
        // HTML input min is inclusive, so exclusiveMinimum is tricky for floats without step.
        // We'll just use it as min for now, validation might be needed elsewhere.
        if (typeof prop.exclusiveMinimum === 'number') return prop.exclusiveMinimum;
    }
    return undefined;
};
</script>

<template>
    <div class="flex flex-col gap-2 min-w-[150px]">
        <div v-for="(prop, key) in properties" :key="key" class="flex flex-col gap-1">
            <div class="flex items-center justify-between">
                <label class="text-[10px] font-medium text-slate-600 select-none" :title="prop.description">
                    {{ prop.title || key }}
                </label>
                <span v-if="prop.description" class="text-[8px] text-slate-400 cursor-help"
                    :title="prop.description">(?)</span>
            </div>

            <!-- Boolean -->
            <div v-if="prop.type === 'boolean'" class="flex items-center h-5">
                <input type="checkbox" :checked="modelValue[key] ?? prop.default"
                    @change="(e) => updateField(key, (e.target as HTMLInputElement).checked)"
                    class="rounded border-slate-300 text-blue-600 focus:ring-blue-500 h-3.5 w-3.5 cursor-pointer" />
            </div>

            <!-- Integer/Number -->
            <input v-else-if="prop.type === 'integer' || prop.type === 'number'" type="number"
                :value="modelValue[key] ?? prop.default"
                @input="(e) => updateField(key, Number((e.target as HTMLInputElement).value))" :min="getMinValue(prop)"
                :max="prop.maximum" :step="prop.type === 'integer' ? 1 : 'any'"
                class="text-[10px] px-1.5 py-1 border border-slate-300 rounded focus:outline-none focus:border-blue-500 w-full bg-slate-50" />

            <!-- Enum (Select) -->
            <select v-else-if="prop.enum" :value="modelValue[key] ?? prop.default"
                @change="(e) => updateField(key, (e.target as HTMLSelectElement).value)"
                class="text-[10px] px-1.5 py-1 border border-slate-300 rounded focus:outline-none focus:border-blue-500 w-full bg-slate-50">
                <option v-for="opt in prop.enum" :key="opt" :value="opt">{{ opt }}</option>
            </select>

            <!-- String -->
            <input v-else-if="prop.type === 'string'" :value="modelValue[key] ?? prop.default"
                @input="(e) => updateField(key, (e.target as HTMLInputElement).value)"
                class="text-[10px] px-1.5 py-1 border border-slate-300 rounded focus:outline-none focus:border-blue-500 w-full bg-slate-50" />

            <!-- Array -->
            <input v-else-if="prop.type === 'array'" :value="JSON.stringify(modelValue[key] ?? prop.default)" @input="(e) => {
                try {
                    const val = JSON.parse((e.target as HTMLInputElement).value);
                    updateField(key, val);
                } catch {
                    // Ignore JSON parse errors for now
                }
            }"
                class="text-[10px] px-1.5 py-1 border border-slate-300 rounded focus:outline-none focus:border-blue-500 w-full bg-slate-50 font-mono" />

            <!-- Object -->
            <textarea v-else :value="JSON.stringify(modelValue[key] ?? prop.default)" @input="(e) => {
                try {
                    const val = JSON.parse((e.target as HTMLTextAreaElement).value);
                    updateField(key, val);
                } catch {
                    // Ignore JSON parse errors for now
                }
            }" class="text-[10px] px-1.5 py-1 border border-slate-300 rounded focus:outline-none focus:border-blue-500 w-full bg-slate-50 font-mono h-7"
                rows="5" />


        </div>
    </div>
</template>
