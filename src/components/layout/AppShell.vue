<script setup lang="ts">
import { onMounted, ref, watch } from "vue";
import { useI18n } from "vue-i18n";
import { Moon, PanelLeft, PanelRight, RefreshCw, Sun } from "lucide-vue-next";

import FlowCanvas from "../graph/FlowCanvas.vue";
import BreadcrumbNav from "../panels/BreadcrumbNav.vue";
import SystemOverviewPanel from "../panels/SystemOverviewPanel.vue";
import BlockInspectorPanel from "../panels/BlockInspectorPanel.vue";

import { useSystemStore } from "@/stores/systemStore";
import { useUiStore } from "@/stores/uiStore";
import { useSystemSync } from "@/composables/useSystemSync";

const systemStore = useSystemStore();
const uiStore = useUiStore();
const { t } = useI18n();

const workspaceReady = ref(false);

useSystemSync();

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
  } catch (cause) {
    console.error("workspace bootstrap failed", cause);
  } finally {
    workspaceReady.value = true;
  }
});

async function reload() {
  try {
    await systemStore.loadSystem();
    uiStore.pushToast({
      title: t("toast.systemUpdated"),
      tone: "success",
    });
  } catch (cause) {
    uiStore.pushToast({
      title: t("errors.loadSystem"),
      description: cause instanceof Error ? cause.message : undefined,
      tone: "danger",
    });
  }
}
</script>

<template>
  <div class="flex h-full flex-col bg-(--shell-bg)">
    <!-- Toolbar -->
    <header
      class="flex items-center justify-between border-b border-(--border-color) bg-(--panel-bg) px-3 py-2"
    >
      <div class="flex items-center gap-3">
        <div class="text-sm font-semibold text-(--text-primary)">
          {{ t("common.appName") }}
        </div>
        <BreadcrumbNav />
      </div>

      <div class="flex items-center gap-1">
        <button
          class="flex h-7 w-7 items-center justify-center rounded text-(--text-muted) hover:bg-(--panel-muted) hover:text-(--text-secondary)"
          :title="t('common.reload')"
          @click="reload"
        >
          <RefreshCw class="h-4 w-4" />
        </button>
        <button
          class="flex h-7 w-7 items-center justify-center rounded text-(--text-muted) hover:bg-(--panel-muted) hover:text-(--text-secondary)"
          @click="uiStore.toggleTheme"
        >
          <Sun v-if="uiStore.theme === 'dark'" class="h-4 w-4" />
          <Moon v-else class="h-4 w-4" />
        </button>
        <button
          class="flex h-7 w-7 items-center justify-center rounded text-(--text-muted) hover:bg-(--panel-muted) hover:text-(--text-secondary)"
          :class="{
            'bg-(--panel-muted) text-(--text-secondary)': uiStore.leftPanelOpen,
          }"
          @click="uiStore.leftPanelOpen = !uiStore.leftPanelOpen"
        >
          <PanelLeft class="h-4 w-4" />
        </button>
        <button
          class="flex h-7 w-7 items-center justify-center rounded text-(--text-muted) hover:bg-(--panel-muted) hover:text-(--text-secondary)"
          :class="{
            'bg-(--panel-muted) text-(--text-secondary)':
              uiStore.rightPanelOpen,
          }"
          @click="uiStore.rightPanelOpen = !uiStore.rightPanelOpen"
        >
          <PanelRight class="h-4 w-4" />
        </button>
      </div>
    </header>

    <!-- Main workspace -->
    <div v-if="workspaceReady" class="flex min-h-0 flex-1 gap-1 px-1 pb-1">
      <SystemOverviewPanel
        v-if="uiStore.leftPanelOpen"
        class="w-64 shrink-0 overflow-hidden rounded-md border border-(--border-color) bg-(--panel-bg)"
      />
      <FlowCanvas class="min-w-0 flex-1" />
      <BlockInspectorPanel
        v-if="uiStore.rightPanelOpen"
        class="w-64 shrink-0 overflow-hidden rounded-md border border-(--border-color) bg-(--panel-bg)"
      />
    </div>

    <!-- Toasts -->
    <div
      class="pointer-events-none fixed bottom-3 right-3 z-50 flex flex-col gap-2"
    >
      <div
        v-for="toast in uiStore.toasts"
        :key="toast.id"
        class="pointer-events-auto flex w-72 items-start gap-2 rounded-md border bg-(--card-bg) px-3 py-2 shadow-lg"
        :class="{
          'border-(--success)': toast.tone === 'success',
          'border-(--warning)': toast.tone === 'warning',
          'border-(--danger)': toast.tone === 'danger',
          'border-(--accent)': toast.tone === 'info',
        }"
      >
        <div class="flex-1">
          <div class="text-sm font-medium text-(--text-primary)">
            {{ toast.title }}
          </div>
          <div v-if="toast.description" class="text-xs text-(--text-muted)">
            {{ toast.description }}
          </div>
        </div>
        <button
          class="text-(--text-disabled) hover:text-(--text-secondary)"
          @click="uiStore.removeToast(toast.id)"
        >
          ✕
        </button>
      </div>
    </div>
  </div>
</template>
