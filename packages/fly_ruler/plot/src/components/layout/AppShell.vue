<script setup lang="ts">
/**
 * 工作区外壳：装配共享顶栏、左右面板、画布与检查器，并负责启动引导与确认对话框。
 *
 * 顶栏、面板拖拽与 Toast 展示都来自共享 UI 层，因此 Plot 与 Graph 的观感一致；
 * 这里的职责只剩状态接线、重载与对话框动作的执行。
 */
import { computed, nextTick, onMounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { AlertTriangle, X, Files, FileCode2, Terminal, SlidersHorizontal } from 'lucide-vue-next'

import {
  BaseButton,
  BaseDialog,
  BaseToastRegion,
  PanelResizeHandle,
  applyTheme,
  PANEL_MAX_WIDTH,
  PANEL_MIN_WIDTH,
} from '@ui'

import PlotTopBar from './PlotTopBar.vue'
import SourceLibraryPanel from '../workspace/SourceLibraryPanel.vue'
import ChartCanvas from '../workspace/ChartCanvas.vue'
import ChartInspectorDrawer from '../workspace/ChartInspectorDrawer.vue'

import { useCatalogStore } from '@/stores/catalogStore'
import { useSeriesStore } from '@/stores/seriesStore'
import { useChartStore } from '@/stores/chartStore'
import { useScriptStore } from '@/stores/scriptStore'
import ScriptEditorPanel from '../workspace/ScriptEditorPanel.vue'
import { useUiStore } from '@/stores/uiStore'
import { useCatalogSync } from '@/composables/useCatalogSync'
import { useWorkspacePersistence } from '@/composables/useWorkspacePersistence'
import {
  DIALOG_REMOVE_CHART,
  DIALOG_REMOVE_CURVE,
  dialogChartId,
  dialogCurveKey,
} from '@/utils/dialog'

const catalogStore = useCatalogStore()
const chartStore = useChartStore()
const seriesStore = useSeriesStore()
const scripts = useScriptStore()
const uiStore = useUiStore()
const { t } = useI18n()
const workspaceReady = ref(false)

const { hydrate } = useWorkspacePersistence()
const { connected } = useCatalogSync()

/** Toast 语气标签。 */
const toastLabels = computed(() => ({
  info: t('toast.info'),
  success: t('toast.success'),
  warning: t('toast.warning'),
  danger: t('toast.danger'),
  close: t('toast.close'),
}))

/** 确认对话框的标题、说明与语气，按动作种类推导。 */
const dialogConfig = computed(() => {
  if (uiStore.dialog.kind === DIALOG_REMOVE_CHART) {
    return {
      title: t('chart.removeTitle'),
      description: t('chart.removeDescription'),
      tone: 'danger' as const,
    }
  }
  if (uiStore.dialog.kind === DIALOG_REMOVE_CURVE) {
    return {
      title: t('inspector.removeCurveTitle'),
      description: t('inspector.removeCurveDescription'),
      tone: 'danger' as const,
    }
  }
  return {
    title: t('inspector.removeCurveTitle'),
    description: t('inspector.removeCurveDescription'),
    tone: 'danger' as const,
  }
})

watch(
  () => uiStore.theme,
  (theme) => applyTheme(theme),
  { immediate: true },
)

watch(
  () => seriesStore.warnings.length,
  (count, previous) => {
    if (count > (previous ?? 0)) {
      uiStore.pushToast({
        title: t('plot.warnings', { count }),
        description: seriesStore.warnings[count - 1],
        tone: 'warning',
      })
    }
  },
)

onMounted(async () => {
  try {
    await catalogStore.loadCatalog()
    await hydrate()
    await scripts.initialize()
    if (!catalogStore.activeSourceId && catalogStore.catalog[0]?.id) {
      await catalogStore.setActiveSource(catalogStore.catalog[0].id)
    }
  } catch (cause) {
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

function toggleScript() {
  scripts.open = !scripts.open
  scripts.panelTab = 'code'
}
function openLogs() {
  scripts.open = true
  scripts.panelTab = 'logs'
}

/** 重载目录：重新枚举数据源，并让已加载的数据源与曲线缓存失效。 */
async function reloadCatalog(): Promise<void> {
  try {
    await catalogStore.loadCatalog()
    await Promise.all(
      Object.keys(catalogStore.loadedSources).map((sourceId) =>
        catalogStore.reloadSource(sourceId),
      ),
    )
    seriesStore.invalidateCache()
    uiStore.pushToast({
      title: t('toolbar.reloadTitle'),
      description: t('toolbar.reloadDescription'),
      tone: 'success',
    })
  } catch (cause) {
    uiStore.pushToast({
      title: t('toolbar.reloadFailedTitle'),
      description: cause instanceof Error ? cause.message : t('toolbar.reloadFailedDescription'),
      tone: 'danger',
    })
  }
}

/** 执行确认对话框对应的动作。 */
async function confirmDialog(): Promise<void> {
  const payload = uiStore.dialog.payload
  const kind = uiStore.dialog.kind

  if (kind === DIALOG_REMOVE_CHART) {
    const chartId = dialogChartId(payload)
    if (chartId) {
      chartStore.removeChart(chartId)
      uiStore.pushToast({ title: t('shell.chartRemoved'), tone: 'info' })
    }
  } else if (kind === DIALOG_REMOVE_CURVE) {
    const chartId = dialogChartId(payload)
    const curveKey = dialogCurveKey(payload)
    if (chartId && curveKey) {
      chartStore.removeCurveFromChart(chartId, curveKey)
      uiStore.pushToast({ title: t('shell.curveRemoved'), tone: 'info' })
    }
  }

  uiStore.closeDialog()
}
</script>

<template>
  <div class="plot-workbench">
    <PlotTopBar @reload="reloadCatalog" />

    <div v-if="workspaceReady" class="plot-body">
      <nav class="activity-bar" :aria-label="t('workbench.workspace')">
        <button
          :class="{ active: uiStore.leftPanelOpen }"
          :title="t('common.sources')"
          :aria-label="t('common.sources')"
          @click="uiStore.toggleLeftPanel()"
        >
          <Files :size="19" />
        </button>
        <button
          :class="{ active: scripts.open }"
          :title="t('workbench.script')"
          :aria-label="t('workbench.script')"
          @click="toggleScript()"
        >
          <FileCode2 :size="19" />
        </button>
        <button :title="t('workbench.logs')" :aria-label="t('workbench.logs')" @click="openLogs()">
          <Terminal :size="19" />
        </button>
        <button
          :class="{ active: uiStore.rightPanelOpen }"
          :title="t('common.inspector')"
          :aria-label="t('common.inspector')"
          @click="uiStore.toggleRightPanel()"
        >
          <SlidersHorizontal :size="19" />
        </button>
      </nav>
      <aside
        v-if="uiStore.leftPanelOpen"
        class="plot-sidebar"
        :style="{ width: `${uiStore.leftPanelWidth}px` }"
      >
        <SourceLibraryPanel />
      </aside>
      <PanelResizeHandle
        v-if="uiStore.leftPanelOpen"
        class="plot-column-divider"
        side="left"
        :value="uiStore.leftPanelWidth"
        :min="PANEL_MIN_WIDTH"
        :max="PANEL_MAX_WIDTH"
        :label="t('layout.resizeLeftPanel')"
        @resize="uiStore.setLeftPanelWidth($event, false)"
        @resize-end="uiStore.setLeftPanelWidth($event)"
      />

      <main class="plot-main">
        <div
          v-if="seriesStore.warnings.length"
          role="status"
          class="flex items-center gap-2 rounded-md border border-(--warning)/40 bg-(--warning)/10 px-2 py-1 text-[11px] text-(--warning)"
        >
          <AlertTriangle :size="13" />
          <span class="flex-1 truncate" :title="seriesStore.warnings.join('\n')">
            {{ t('plot.warnings', { count: seriesStore.warnings.length }) }}
          </span>
          <BaseButton
            size="xs"
            tone="ghost"
            :title="t('common.clear')"
            @click="seriesStore.warnings = []"
          >
            <X :size="12" />
          </BaseButton>
        </div>
        <div v-show="!scripts.maximized || !scripts.open" class="min-h-0 flex-1 overflow-hidden">
          <ChartCanvas />
        </div>
        <PanelResizeHandle
          v-if="scripts.open && !scripts.maximized"
          side="bottom"
          class="editor-divider"
          :value="scripts.height"
          :min="180"
          :max="1000"
          :label="t('workbench.resizeEditor')"
          @resize="scripts.height = $event"
        />
        <ScriptEditorPanel />
      </main>

      <PanelResizeHandle
        v-if="uiStore.rightPanelOpen"
        class="plot-column-divider"
        side="right"
        :value="uiStore.rightPanelWidth"
        :min="PANEL_MIN_WIDTH"
        :max="PANEL_MAX_WIDTH"
        :label="t('layout.resizeRightPanel')"
        @resize="uiStore.setRightPanelWidth($event, false)"
        @resize-end="uiStore.setRightPanelWidth($event)"
      />
      <aside
        v-if="uiStore.rightPanelOpen"
        class="plot-inspector"
        :style="{ width: `${uiStore.rightPanelWidth}px` }"
      >
        <ChartInspectorDrawer />
      </aside>
    </div>
    <div v-else class="flex flex-1 items-center justify-center text-[11px] text-(--text-muted)">
      {{ t('common.loading') }}
    </div>

    <footer class="plot-status">
      <span class="status-dot" :class="{ online: connected }" /><span>{{
        connected ? t('workbench.connected') : t('workbench.disconnected')
      }}</span
      ><span class="status-chart-count">{{
        t('common.chartsCount', { count: chartStore.charts.length })
      }}</span
      ><button @click="openLogs()"><Terminal :size="13" />{{ t('workbench.logs') }}</button>
    </footer>
    <BaseToastRegion
      :toasts="uiStore.toasts"
      :labels="toastLabels"
      @dismiss="uiStore.removeToast"
    />
    <BaseDialog
      :open="uiStore.dialog.open"
      :title="dialogConfig.title"
      :description="dialogConfig.description"
      :tone="dialogConfig.tone"
      :confirm-label="t('dialog.confirm')"
      :cancel-label="t('dialog.cancel')"
      @cancel="uiStore.closeDialog()"
      @confirm="confirmDialog"
    />
  </div>
</template>
