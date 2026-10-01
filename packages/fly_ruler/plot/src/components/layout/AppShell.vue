<script setup lang="ts">
/**
 * 工作区外壳：启动时加载目录并恢复工作区快照，装配主题、目录同步与各部分面板。
 */
import { nextTick, onMounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'

import WorkspaceToolbar from '../workspace/WorkspaceToolbar.vue'
import SourceLibraryPanel from '../workspace/SourceLibraryPanel.vue'
import ChartCanvas from '../workspace/ChartCanvas.vue'
import ChartInspectorDrawer from '../workspace/ChartInspectorDrawer.vue'
import CompareBasketPanel from '../workspace/CompareBasketPanel.vue'
import BaseDialog from '../base/BaseDialog.vue'
import BaseToastRegion from '../base/BaseToastRegion.vue'

import { useCatalogStore } from '@/stores/catalogStore'
import { useChartStore } from '@/stores/chartStore'
import { useSeriesStore } from '@/stores/seriesStore'
import { useUiStore } from '@/stores/uiStore'
import { useCatalogSync } from '@/composables/useCatalogSync'
import { useWorkspacePersistence } from '@/composables/useWorkspacePersistence'

const catalogStore = useCatalogStore()
const chartStore = useChartStore()
const seriesStore = useSeriesStore()
const uiStore = useUiStore()
const { t } = useI18n()
const workspaceReady = ref(false)

const { hydrate } = useWorkspacePersistence()
useCatalogSync()

watch(
  () => uiStore.theme,
  (theme) => {
    document.documentElement.dataset.theme = theme
    document.body.dataset.theme = theme
  },
  { immediate: true },
)

onMounted(async () => {
  try {
    await catalogStore.loadCatalog()
    await hydrate()
    if (!catalogStore.activeSourceId && catalogStore.catalog[0]?.id) {
      await catalogStore.setActiveSource(catalogStore.catalog[0].id)
      const activeRange = catalogStore.activeTimeRange
      seriesStore.setQueryWindow({
        start: activeRange.min,
        end: activeRange.max,
      })
    }
  } catch (cause) {
    console.error('workspace bootstrap failed', cause)
    uiStore.pushToast({
      title: t('errors.requestFailed', { status: 'workspace' }),
      description: cause instanceof Error ? cause.message : undefined,
      tone: 'warning',
    })
  } finally {
    await nextTick()
    workspaceReady.value = true
  }
})

/** 执行确认框对应的操作（删除图表、清空对比篮、移除曲线）并给出提示。 */
function confirmDialog() {
  const payload = uiStore.dialog.payload
  if (!payload) {
    uiStore.closeDialog()
    return
  }

  if (payload.kind === 'remove-chart') {
    chartStore.removeChart(payload.chartId)
    uiStore.pushToast({
      title: t('shell.chartRemoved'),
      tone: 'info',
    })
  } else if (payload.kind === 'clear-basket') {
    seriesStore.clearBasket()
    uiStore.pushToast({
      title: t('shell.basketCleared'),
      tone: 'info',
    })
  } else if (payload.kind === 'remove-curve') {
    chartStore.removeCurveFromChart(payload.chartId, payload.curveKey)
    uiStore.pushToast({
      title: t('shell.curveRemoved'),
      tone: 'info',
    })
  }

  uiStore.closeDialog()
}
</script>

<template>
  <div class="app-shell">
    <WorkspaceToolbar />
    <div v-if="workspaceReady" class="workbench">
      <SourceLibraryPanel v-if="uiStore.leftPanelOpen" class="workbench-left" />
      <main class="workspace-main">
        <ChartCanvas />
        <BaseToastRegion :toasts="uiStore.toasts" @dismiss="uiStore.dismissToast" />
      </main>
      <ChartInspectorDrawer v-if="uiStore.rightPanelOpen" class="workbench-right" />
    </div>
    <div v-else class="workspace-loading">
      <div>{{ t('common.workspace') }}...</div>
    </div>
    <CompareBasketPanel v-if="uiStore.basketOpen" />

    <BaseDialog
      :open="uiStore.dialog.open"
      :title="uiStore.dialog.title"
      :description="uiStore.dialog.description"
      :tone="uiStore.dialog.tone"
      @cancel="uiStore.closeDialog()"
      @confirm="confirmDialog"
    />
  </div>
</template>
