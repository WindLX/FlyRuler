<script setup lang="ts">
/**
 * 工作区外壳：装配共享顶栏、左右面板、画布与检查器，并负责启动引导与确认对话框。
 *
 * 顶栏、面板拖拽与 Toast 展示都来自共享 UI 层，因此 Plot 与 Graph 的观感一致；
 * 这里的职责只剩状态接线、重载与对话框动作的执行。
 */
import { computed, nextTick, onMounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { AlertTriangle, X } from 'lucide-vue-next'

import {
  AppTopBar,
  BaseButton,
  BaseDialog,
  BaseToastRegion,
  PanelResizeHandle,
  applyTheme,
  PANEL_MAX_WIDTH,
  PANEL_MIN_WIDTH,
  type AppTopBarLabels,
  type AppTopBarLocale,
} from '@ui'

import WorkspaceToolbar from '../workspace/WorkspaceToolbar.vue'
import SourceLibraryPanel from '../workspace/SourceLibraryPanel.vue'
import ChartCanvas from '../workspace/ChartCanvas.vue'
import ChartInspectorDrawer from '../workspace/ChartInspectorDrawer.vue'

import { useCatalogStore } from '@/stores/catalogStore'
import { useSeriesStore } from '@/stores/seriesStore'
import { useChartStore } from '@/stores/chartStore'
import { useTemplateStore } from '@/stores/templateStore'
import { useUiStore } from '@/stores/uiStore'
import { useCatalogSync } from '@/composables/useCatalogSync'
import { useWorkspacePersistence } from '@/composables/useWorkspacePersistence'
import { setAppLocale, type AppLocale } from '@/i18n'
import {
  DIALOG_REMOVE_CHART,
  DIALOG_REMOVE_CURVE,
  DIALOG_REMOVE_TEMPLATE,
  dialogChartId,
  dialogCurveKey,
  dialogSlug,
} from '@/utils/dialog'

const catalogStore = useCatalogStore()
const chartStore = useChartStore()
const seriesStore = useSeriesStore()
const templateStore = useTemplateStore()
const uiStore = useUiStore()
const { t, locale } = useI18n()
const workspaceReady = ref(false)

const { hydrate } = useWorkspacePersistence()
useCatalogSync()

/** 顶栏按钮文案。 */
const topBarLabels = computed<AppTopBarLabels>(() => ({
  reload: t('common.reload'),
  overview: t('common.sources'),
  inspector: t('common.inspector'),
  dark: t('common.dark'),
  light: t('common.light'),
  language: t('common.language'),
}))

/** 语言下拉选项。 */
const locales = computed<AppTopBarLocale[]>(() => [
  { value: 'zh-CN', label: t('common.localeZhCN') },
  { value: 'en-US', label: t('common.localeEnUS') },
])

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
    title: t('toolbar.templateDeleteTitle'),
    description: t('toolbar.templateDeleteDescription'),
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

/**
 * 切换语言并持久化。
 *
 * @param value 新的语言代码。
 */
function changeLocale(value: string): void {
  setAppLocale(value as AppLocale)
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
  } else if (kind === DIALOG_REMOVE_TEMPLATE) {
    const slug = dialogSlug(payload)
    if (slug) {
      try {
        await templateStore.remove(slug)
        uiStore.pushToast({
          title: t('toolbar.templateDeletedTitle'),
          description: t('toolbar.templateDeletedDescription'),
          tone: 'success',
        })
      } catch (cause) {
        uiStore.pushToast({
          title: t('plot.operationFailed'),
          description: cause instanceof Error ? cause.message : undefined,
          tone: 'danger',
        })
      }
    }
  }

  uiStore.closeDialog()
}
</script>

<template>
  <div class="flex h-full flex-col bg-(--shell-bg)">
    <AppTopBar
      :app-name="t('common.appName')"
      :workspace-label="t('common.workspace')"
      :description="t('toolbar.description')"
      :labels="topBarLabels"
      :theme="uiStore.theme"
      :left-panel-open="uiStore.leftPanelOpen"
      :right-panel-open="uiStore.rightPanelOpen"
      :locale="locale"
      :locales="locales"
      @reload="reloadCatalog"
      @toggle-left="uiStore.toggleLeftPanel()"
      @toggle-right="uiStore.toggleRightPanel()"
      @toggle-theme="uiStore.toggleTheme()"
      @update:locale="changeLocale"
    >
      <template #actions>
        <WorkspaceToolbar />
      </template>
    </AppTopBar>

    <div v-if="workspaceReady" class="flex min-h-0 flex-1 overflow-hidden px-1 pb-1">
      <aside
        v-if="uiStore.leftPanelOpen"
        class="min-h-0 shrink-0 overflow-hidden rounded-md border border-(--border-color) bg-(--panel-bg)"
        :style="{ width: `${uiStore.leftPanelWidth}px` }"
      >
        <SourceLibraryPanel />
      </aside>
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

      <main class="flex min-w-0 flex-1 flex-col gap-1">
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
        <ChartCanvas class="min-h-0 flex-1" />
      </main>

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
      <aside
        v-if="uiStore.rightPanelOpen"
        class="min-h-0 shrink-0 overflow-hidden"
        :style="{ width: `${uiStore.rightPanelWidth}px` }"
      >
        <ChartInspectorDrawer />
      </aside>
    </div>
    <div v-else class="flex flex-1 items-center justify-center text-[11px] text-(--text-muted)">
      {{ t('common.loading') }}
    </div>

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
