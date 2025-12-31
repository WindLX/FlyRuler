<script setup lang="ts">
import { computed, ref } from 'vue';
import { Search, ChevronDown, ChevronRight, Box, Info } from 'lucide-vue-next';
import type { BlockMetadata } from '../types/schema';
import { getCategoryTheme } from '../config/theme';

const props = defineProps<{
    catalog: BlockMetadata[]
}>();

const searchQuery = ref('');
const expandedCategories = ref<Record<string, boolean>>({});

// Initialize all categories as expanded by default
const groupedCatalog = computed(() => {
    const groups: Record<string, BlockMetadata[]> = {};
    const sortedCatalog = [...props.catalog].sort((a, b) => a.type_id.localeCompare(b.type_id));

    sortedCatalog.forEach(block => {
        if (searchQuery.value && !block.type_id.toLowerCase().includes(searchQuery.value.toLowerCase())) {
            return;
        }
        const cat = block.category || 'Uncategorized';
        if (!groups[cat]) groups[cat] = [];
        groups[cat].push(block);
    });

    // Ensure categories are initialized in expanded state if not set
    Object.keys(groups).forEach(cat => {
        if (expandedCategories.value[cat] === undefined) {
            expandedCategories.value[cat] = true;
        }
    });

    return groups;
});

const toggleCategory = (cat: string) => {
    expandedCategories.value[cat] = !expandedCategories.value[cat];
};

// 开始拖拽时，传输 type_id
const onDragStart = (event: DragEvent, typeId: string) => {
    if (event.dataTransfer) {
        event.dataTransfer.setData('application/flyruler-block', typeId);
        event.dataTransfer.effectAllowed = 'move';
    }
};
</script>

<template>
    <div class="w-64 border-r bg-slate-50 h-full flex flex-col">
        <div class="p-3 border-b bg-white flex flex-col gap-2">
            <div class="font-bold text-slate-800 flex items-center gap-2">
                <Box class="w-4 h-4 text-blue-600" />
                Block Library
            </div>
            <div class="relative">
                <Search class="w-3.5 h-3.5 absolute left-2 top-1/2 -translate-y-1/2 text-slate-400" />
                <input v-model="searchQuery" type="text" placeholder="Search blocks..."
                    class="w-full pl-7 pr-2 py-1 text-xs border rounded bg-slate-50 focus:bg-white focus:outline-none focus:ring-1 focus:ring-blue-500 transition-colors" />
            </div>
        </div>

        <div class="flex-1 overflow-y-auto p-2 space-y-1">
            <div v-for="(blocks, category) in groupedCatalog" :key="category" class="select-none">
                <!-- Category Header -->
                <div @click="toggleCategory(category as string)"
                    class="flex items-center gap-1.5 px-2 py-1.5 hover:bg-slate-200 rounded cursor-pointer transition-colors">
                    <component :is="expandedCategories[category as string] ? ChevronDown : ChevronRight"
                        class="w-3 h-3 text-slate-500" />
                    <div class="w-2 h-2 rounded-full" :class="getCategoryTheme(category as string).sidebarIndicator">
                    </div>
                    <span class="text-xs font-semibold text-slate-700">{{ category }}</span>
                    <span class="ml-auto text-[10px] text-slate-400 bg-slate-100 px-1.5 rounded-full">{{ blocks.length
                    }}</span>
                </div>

                <!-- Blocks List -->
                <div v-show="expandedCategories[category as string]" class="pl-3 mt-1 space-y-1">
                    <div v-for="block in blocks" :key="block.type_id"
                        class="group relative flex items-center gap-2 p-2 bg-white border border-slate-200 rounded cursor-grab hover:border-blue-400 hover:shadow-sm transition-all"
                        :draggable="true" @dragstart="(e) => onDragStart(e, block.type_id)">

                        <!-- Color Strip -->
                        <div class="absolute left-0 top-0 bottom-0 w-1 rounded-l"
                            :class="getCategoryTheme(category as string).sidebarIndicator"></div>

                        <div class="flex-1 ml-1 min-w-0">
                            <div class="font-medium text-xs text-slate-700 truncate group-hover:text-blue-700">{{
                                block.type_id }}</div>
                            <div class="text-[10px] text-slate-400 truncate">{{ block.doc || 'No description' }}</div>
                        </div>

                        <!-- Info Icon (Tooltip trigger could go here) -->
                        <div v-if="block.doc" class="opacity-0 group-hover:opacity-100 transition-opacity"
                            :title="block.doc">
                            <Info class="w-3 h-3 text-slate-400 hover:text-blue-500" />
                        </div>
                    </div>
                </div>
            </div>

            <div v-if="Object.keys(groupedCatalog).length === 0" class="p-4 text-center text-xs text-slate-400">
                No blocks found.
            </div>
        </div>
    </div>
</template>