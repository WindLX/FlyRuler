<script setup lang="ts">
import { useUiStore } from '../stores/uiStore';
import { useEditorStore } from '../stores/editorStore';
import {
    Save,
    FolderOpen,
    Box,
    CheckCircle2,
    Play,
    BarChart2,
    Settings,
    Cpu,
    Activity,
    Share
} from 'lucide-vue-next';

const uiStore = useUiStore();
const editorStore = useEditorStore();

const tabs = [
    { name: 'Modeling', label: 'Modeling' },
    { name: 'Simulation', label: 'Simulation' },
    { name: 'Analysis', label: 'Analysis' },
];

const switchTab = (tabName: string) => {
    uiStore.activeTab = tabName;

    // Auto-switch view based on tab
    if (tabName === 'Modeling') uiStore.setView('modeling');
    if (tabName === 'Simulation') uiStore.setView('simulation');
    if (tabName === 'Analysis') uiStore.setView('analysis');
};
</script>

<template>
    <div class="flex flex-col bg-white border-b border-slate-200 shadow-sm z-20">
        <!-- Tab Headers -->
        <div class="flex px-2 bg-slate-100 border-b border-slate-200">
            <button v-for="tab in tabs" :key="tab.name" @click="switchTab(tab.name)"
                class="px-4 py-1.5 text-xs font-medium transition-colors border-t-2" :class="[
                    uiStore.activeTab === tab.name
                        ? 'bg-white text-blue-700 border-blue-600 border-x border-x-slate-200 -mb-px pb-2'
                        : 'text-slate-600 border-transparent hover:bg-slate-200'
                ]">
                {{ tab.label }}
            </button>
        </div>

        <!-- Toolbar Area (Ribbon) -->
        <div class="h-20 px-4 py-2 flex items-center gap-2 bg-slate-50 overflow-x-auto">
            <!-- Modeling Tab -->
            <div v-if="uiStore.activeTab === 'Modeling'" class="flex gap-2">

                <div
                    class="group flex flex-col items-center gap-1 p-2 rounded hover:bg-slate-200 cursor-pointer min-w-[60px]">
                    <FolderOpen :size="24"
                        class="text-slate-600 group-hover:text-blue-600 transition-colors duration-300" />
                    <span class="text-[10px] text-slate-600">Open</span>
                </div>
                <div
                    class="group flex flex-col items-center gap-1 p-2 rounded hover:bg-slate-200 cursor-pointer min-w-[60px]">
                    <Save :size="24" class="text-slate-600 group-hover:text-blue-600 transition-colors duration-300" />
                    <span class="text-[10px] text-slate-600">Save</span>
                </div>

                <div class="w-px h-12 bg-slate-300 mx-1"></div>

                <div class="group flex flex-col items-center gap-1 p-2 rounded hover:bg-slate-200 cursor-pointer min-w-[60px]"
                    :class="{ 'bg-blue-100': uiStore.showLibrary }" @click="uiStore.showLibrary = !uiStore.showLibrary">
                    <Box :size="24" class="text-slate-600 group-hover:text-blue-600 transition-colors duration-300" />
                    <span class="text-[10px] text-slate-600">Library</span>
                </div>

                <div class="w-px h-12 bg-slate-300 mx-1"></div>

                <div class="group flex flex-col items-center gap-1 p-2 rounded hover:bg-slate-200 cursor-pointer min-w-[60px]"
                    @click="editorStore.validateSystem">
                    <CheckCircle2 :size="24"
                        class="text-slate-600 group-hover:text-green-600 transition-colors duration-300" />
                    <span class="text-[10px] text-slate-600">Validate</span>
                </div>
                <div class="group flex flex-col items-center gap-1 p-2 rounded hover:bg-slate-200 cursor-pointer min-w-[60px]"
                    @click="uiStore.showCompileModal = true">
                    <Cpu :size="24" class="text-slate-600 group-hover:text-orange-600 transition-colors duration-300" />
                    <span class="text-[10px] text-slate-600">Build</span>
                </div>
                <div class="group flex flex-col items-center gap-1 p-2 rounded hover:bg-slate-200 cursor-pointer min-w-[60px]"
                    :class="{ 'bg-blue-100': uiStore.showModelingConfig }"
                    @click="uiStore.showModelingConfig = !uiStore.showModelingConfig">
                    <Settings :size="24"
                        class="text-slate-600 group-hover:text-slate-800 transition-colors duration-300" />
                    <span class="text-[10px] text-slate-600">Config</span>
                </div>
            </div>


            <!-- Simulation Tab -->
            <div v-if="uiStore.activeTab === 'Simulation'" class="flex gap-2">
                <div
                    class="group flex flex-col items-center gap-1 p-2 rounded hover:bg-slate-200 cursor-pointer min-w-[60px]">
                    <Play :size="24" class="text-slate-600 group-hover:text-green-600 transition-colors duration-300" />
                    <span class="text-[10px] text-slate-600">Run</span>
                </div>
                <div class="group flex flex-col items-center gap-1 p-2 rounded hover:bg-slate-200 cursor-pointer min-w-[60px]"
                    @click="uiStore.setView('simulation')">
                    <BarChart2 :size="24"
                        class="text-slate-600 group-hover:text-blue-600 transition-colors duration-300" />
                    <span class="text-[10px] text-slate-600">Data View</span>
                </div>
                <div class="w-px h-12 bg-slate-300 mx-1"></div>
                <div
                    class="group flex flex-col items-center gap-1 p-2 rounded hover:bg-slate-200 cursor-pointer min-w-[60px]">
                    <Share :size="24" class="text-slate-600 group-hover:text-blue-600 transition-colors duration-300" />
                    <span class="text-[10px] text-slate-600">Export</span>
                </div>
            </div>

            <!-- Analysis Tab -->
            <div v-if="uiStore.activeTab === 'Analysis'" class="flex gap-2">
                <div class="group flex flex-col items-center gap-1 p-2 rounded hover:bg-slate-200 cursor-pointer min-w-[60px]"
                    @click="uiStore.setView('analysis')">
                    <Activity :size="24"
                        class="text-slate-600 group-hover:text-blue-600 transition-colors duration-300" />
                    <span class="text-[10px] text-slate-600">Trim</span>
                </div>
                <div class="group flex flex-col items-center gap-1 p-2 rounded hover:bg-slate-200 cursor-pointer min-w-[60px]"
                    @click="uiStore.setView('analysis')">
                    <Activity :size="24"
                        class="text-slate-600 group-hover:text-purple-600 transition-colors duration-300" />
                    <span class="text-[10px] text-slate-600">Linearize</span>
                </div>
            </div>
        </div>
    </div>
</template>
