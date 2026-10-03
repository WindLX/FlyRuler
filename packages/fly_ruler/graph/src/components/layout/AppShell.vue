<script setup lang="ts">
// 本文件职责：整体三栏布局，装配顶栏、画布与左右面板及拖拽分隔条。
import { computed, onMounted, ref, watch } from 'vue'
import { BaseToastRegion, PanelResizeHandle, applyTheme } from '@ui'
import FlowCanvas from '../graph/FlowCanvas.vue'
import AppTopBar from './AppTopBar.vue'
import SystemOverviewPanel from '../panels/SystemOverviewPanel.vue'
import InspectorPanel from '../panels/InspectorPanel.vue'
import { useSystemStore } from '@/stores/systemStore'
import { useUiStore } from '@/stores/uiStore'
import { PANEL_MAX_WIDTH, PANEL_MIN_WIDTH } from '@/stores/uiStore'
import { useI18n } from 'vue-i18n'

const systemStore = useSystemStore()
const uiStore = useUiStore()
const { t } = useI18n()

const workspaceReady = ref(false)

/** 浮层提示的文案；共享层不读多语言资源，因此由应用侧提供。 */
const toastLabels = computed(() => ({
  info: t('toast.info'),
  success: t('toast.success'),
  warning: t('toast.warning'),
  danger: t('toast.danger'),
  close: t('toast.close'),
}))

watch(
  () => uiStore.theme,
  (theme) => applyTheme(theme),
  { immediate: true },
)

onMounted(async () => {
  try {
    await systemStore.loadSystem()
  } catch {
    // error already set
  } finally {
    workspaceReady.value = true
  }
})
</script>

<template>
  <div class="flex h-full flex-col bg-(--shell-bg)">
    <AppTopBar />

    <div v-if="workspaceReady" class="flex min-h-0 flex-1 overflow-hidden px-1 pb-1">
      <SystemOverviewPanel
        v-if="uiStore.leftPanelOpen"
        id="system-overview-panel"
        class="min-h-0 shrink-0 overflow-hidden rounded-md border border-(--border-color) bg-(--panel-bg)"
        :style="{ width: `${uiStore.leftPanelWidth}px` }"
      />
      <PanelResizeHandle
        v-if="uiStore.leftPanelOpen"
        side="left"
        :value="uiStore.leftPanelWidth"
        :min="PANEL_MIN_WIDTH"
        :max="PANEL_MAX_WIDTH"
        :label="t('layout.resizeLeftPanel')"
        @resize="uiStore.setLeftPanelWidth($event, false)"
        @resize-end="uiStore.setLeftPanelWidth($event)"
      />
      <FlowCanvas class="min-w-0 flex-1" />
      <PanelResizeHandle
        v-if="uiStore.rightPanelOpen"
        side="right"
        :value="uiStore.rightPanelWidth"
        :min="PANEL_MIN_WIDTH"
        :max="PANEL_MAX_WIDTH"
        :label="t('layout.resizeRightPanel')"
        @resize="uiStore.setRightPanelWidth($event, false)"
        @resize-end="uiStore.setRightPanelWidth($event)"
      />
      <InspectorPanel
        v-if="uiStore.rightPanelOpen"
        id="inspector-panel"
        class="min-h-0 shrink-0 overflow-hidden rounded-md border border-(--border-color) bg-(--panel-bg)"
        :style="{ width: `${uiStore.rightPanelWidth}px` }"
      />
    </div>

    <div v-else class="flex min-h-0 flex-1 items-center justify-center px-1 pb-1">
      <div class="text-sm text-(--text-muted)">{{ t('graph.loading') }}</div>
    </div>

    <BaseToastRegion
      :toasts="uiStore.toasts"
      :labels="toastLabels"
      @dismiss="uiStore.removeToast"
    />
  </div>
</template>
