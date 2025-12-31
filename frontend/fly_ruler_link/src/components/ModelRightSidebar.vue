<script setup lang="ts">
import { ref } from 'vue';

const compilerOptions = ref({
    optimizationLevel: 'O2',
    targetPlatform: 'Linux',
    debugSymbols: true,
    strictMode: false
});

</script>

<template>
    <div class="w-64 border-l bg-white h-full flex flex-col">
        <div class="p-4 border-b font-bold bg-slate-50 text-slate-700 flex justify-between items-center">
            <span>Compilation Config</span>
        </div>

        <div class="flex-1 overflow-y-auto p-4 flex flex-col gap-4">
            <div class="flex flex-col gap-1">
                <label class="text-xs font-medium text-slate-600">Optimization Level</label>
                <select v-model="compilerOptions.optimizationLevel" class="text-xs border rounded p-1.5 bg-slate-50">
                    <option value="O0">None (O0)</option>
                    <option value="O1">Basic (O1)</option>
                    <option value="O2">Standard (O2)</option>
                    <option value="O3">Aggressive (O3)</option>
                </select>
            </div>

            <div class="flex flex-col gap-1">
                <label class="text-xs font-medium text-slate-600">Target Platform</label>
                <select v-model="compilerOptions.targetPlatform" class="text-xs border rounded p-1.5 bg-slate-50">
                    <option value="Linux">Linux (x86_64)</option>
                    <option value="Windows">Windows (x86_64)</option>
                    <option value="Embedded">Embedded (ARM)</option>
                </select>
            </div>

            <div class="flex items-center gap-2">
                <input type="checkbox" v-model="compilerOptions.debugSymbols" id="debug"
                    class="rounded border-slate-300 text-blue-600">
                <label for="debug" class="text-xs text-slate-600">Generate Debug Symbols</label>
            </div>

            <div class="flex items-center gap-2">
                <input type="checkbox" v-model="compilerOptions.strictMode" id="strict"
                    class="rounded border-slate-300 text-blue-600">
                <label for="strict" class="text-xs text-slate-600">Strict Mode</label>
            </div>

            <div class="mt-4 pt-4 border-t">
                <button class="w-full bg-blue-600 text-white text-xs py-2 rounded hover:bg-blue-700 transition">
                    Apply Settings
                </button>
            </div>
        </div>
    </div>
</template>
