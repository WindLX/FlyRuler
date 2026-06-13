<script setup lang="ts">
import { onMounted, ref, watch } from "vue";
import FlowCanvas from "../graph/FlowCanvas.vue";
import BaseToastRegion from "../base/BaseToastRegion.vue";
import AppTopBar from "./AppTopBar.vue";
import SystemOverviewPanel from "../panels/SystemOverviewPanel.vue";
import InspectorPanel from "../panels/InspectorPanel.vue";
import { useSystemStore } from "@/stores/systemStore";
import { useUiStore } from "@/stores/uiStore";

const systemStore = useSystemStore();
const uiStore = useUiStore();

const workspaceReady = ref(false);

watch(
  () => uiStore.theme,
  (theme) => {
    document.documentElement.dataset.theme = theme;
    document.body.dataset.theme = theme;
  },
  { immediate: true },
);

onMounted(async () => {
  try {
    await systemStore.loadSystem();
  } catch {
    // error already set
  } finally {
    workspaceReady.value = true;
  }
});
</script>

<template>
  <div class="flex h-full flex-col bg-(--shell-bg)">
    <AppTopBar />

    <div v-if="workspaceReady" class="flex min-h-0 flex-1 gap-1 px-1 pb-1">
      <SystemOverviewPanel
        v-if="uiStore.leftPanelOpen"
        class="min-h-0 w-75 shrink-0 overflow-hidden rounded-md border border-(--border-color) bg-(--panel-bg)"
      />
      <FlowCanvas class="min-w-0 flex-1" />
      <InspectorPanel
        v-if="uiStore.rightPanelOpen"
        class="min-h-0 w-80 shrink-0 overflow-hidden rounded-md border border-(--border-color) bg-(--panel-bg)"
      />
    </div>

    <div
      v-else
      class="flex min-h-0 flex-1 items-center justify-center px-1 pb-1"
    >
      <div class="text-sm text-(--text-muted)">Loading system...</div>
    </div>

    <BaseToastRegion :toasts="uiStore.toasts" @dismiss="uiStore.removeToast" />
  </div>
</template>
