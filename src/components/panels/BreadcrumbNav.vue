<script setup lang="ts">
import { computed } from "vue";
import { ChevronRight, Home } from "lucide-vue-next";
import { useSystemStore } from "@/stores/systemStore";

const systemStore = useSystemStore();

const items = computed(() => {
  const bc = systemStore.breadcrumb;
  return bc.map((name, idx) => ({
    name,
    level: idx,
    isLast: idx === bc.length - 1,
  }));
});

function navigateTo(level: number) {
  systemStore.navigateToLevel(level);
}
</script>

<template>
  <nav class="flex items-center gap-1 px-3 py-2 text-sm">
    <button
      class="flex items-center gap-1 rounded px-1.5 py-0.5 text-(--text-muted) hover:bg-(--panel-muted) hover:text-(--text-secondary) transition-colors"
      @click="navigateTo(0)"
    >
      <Home class="h-3.5 w-3.5" />
    </button>
    <template v-for="item in items.slice(1)" :key="item.level">
      <ChevronRight class="h-3.5 w-3.5 text-(--text-disabled)" />
      <button
        class="rounded px-1.5 py-0.5 transition-colors"
        :class="[
          item.isLast
            ? 'font-medium text-(--text-primary)'
            : 'text-(--text-muted) hover:bg-(--panel-muted) hover:text-(--text-secondary)',
        ]"
        :disabled="item.isLast"
        @click="!item.isLast && navigateTo(item.level)"
      >
        {{ item.name }}
      </button>
    </template>
  </nav>
</template>
