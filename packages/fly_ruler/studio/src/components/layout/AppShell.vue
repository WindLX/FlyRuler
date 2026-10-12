<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref, useTemplateRef, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { DockviewVue, themeDark, themeLight, type DockviewReadyEvent } from 'dockview-vue'
import { Files, Languages, Moon, SlidersHorizontal, Sun } from 'lucide-vue-next'
import { BaseDialog, BaseToastRegion, PanelResizeHandle, applyTheme } from '@ui'
import 'dockview-vue/dist/styles/dockview.css'
import { setAppLocale } from '@/i18n'
import { useStudioStore } from '@/stores/studioStore'
import { useUiStore } from '@/stores/uiStore'
import StudioResourceLibrary from '../workspace/StudioResourceLibrary.vue'
import StudioActiveInspector from '../workspace/StudioActiveInspector.vue'
import { parsePlotView } from '@/types/view'
import {
  DIALOG_REMOVE_CHART,
  DIALOG_REMOVE_CURVE,
  dialogChartId,
  dialogCurveKey,
  dialogDocumentId,
} from '@/utils/dialog'
import { useChartStore } from '@/stores/chartStore'

const studio = useStudioStore()
const ui = useUiStore()
const { t, locale } = useI18n()
const ready = ref(false)
const dockTheme = computed(() => (ui.theme === 'dark' ? themeDark : themeLight))
const shellColumns = computed(
  () =>
    `36px ${ui.leftPanelOpen ? `${ui.leftPanelWidth}px 5px` : '0px 0px'} minmax(0, 1fr) ${ui.rightPanelOpen ? `5px ${ui.rightPanelWidth}px` : '0px 0px'}`,
)
const workspacePath = ref('')
const notice = ref('')
const fileBrowserOpen = ref(false)
const workspaceMenuOpen = ref(false)
const importDialogOpen = ref(false)
const importRootId = ref('')
const legacyPlotInput = useTemplateRef<HTMLInputElement>('legacyPlotInput')
const toastLabels = computed(() => ({
  info: t('toast.info'),
  success: t('toast.success'),
  warning: t('toast.warning'),
  danger: t('toast.danger'),
  close: t('toast.close'),
}))
const dialogConfig = computed(() =>
  ui.dialog.kind === DIALOG_REMOVE_CHART
    ? {
        title: t('chart.removeTitle'),
        description: t('chart.removeDescription'),
        tone: 'danger' as const,
      }
    : {
        title: t('inspector.removeCurveTitle'),
        description: t('inspector.removeCurveDescription'),
        tone: 'danger' as const,
      },
)

function dockReady(event: DockviewReadyEvent) {
  studio.setDockview(event)
  ready.value = true
}
function newPlot() {
  studio.createPlot()
}
async function saveWorkspace() {
  if (!workspacePath.value) {
    notice.value = t('studio.missingPath')
    return
  }
  try {
    await studio.saveFile(workspacePath.value)
    notice.value = t('studio.saved')
  } catch (cause) {
    notice.value = cause instanceof Error ? cause.message : String(cause)
  }
}
async function loadWorkspace() {
  if (!workspacePath.value) return
  try {
    await studio.loadFile(workspacePath.value)
    notice.value = t('studio.loaded')
  } catch (cause) {
    notice.value = cause instanceof Error ? cause.message : String(cause)
  }
}
function saveFromMenu() {
  workspaceMenuOpen.value = false
  void saveWorkspace()
}
function loadFromMenu() {
  workspaceMenuOpen.value = false
  void loadWorkspace()
}
function toggleLocale() {
  setAppLocale(locale.value === 'zh-CN' ? 'en-US' : 'zh-CN')
}
function confirmDialog() {
  const payload = ui.dialog.payload
  const documentId = dialogDocumentId(payload)
  const chartId = dialogChartId(payload)
  if (documentId && chartId && ui.dialog.kind === DIALOG_REMOVE_CHART) {
    useChartStore(documentId).removeChart(chartId)
    ui.pushToast({ title: t('shell.chartRemoved'), tone: 'info' })
  } else if (documentId && chartId && ui.dialog.kind === DIALOG_REMOVE_CURVE) {
    const key = dialogCurveKey(payload)
    if (key) {
      useChartStore(documentId).removeCurveFromChart(chartId, key)
      ui.pushToast({ title: t('shell.curveRemoved'), tone: 'info' })
    }
  }
  ui.closeDialog()
}
async function browseWorkspaceFile() {
  const directory = workspacePath.value.replace(/[\\/][^\\/]*$/, '')
  await studio.browse(directory)
  fileBrowserOpen.value = true
}
async function chooseWorkspaceEntry(entry: { path: string; kind: 'file' | 'directory' }) {
  if (entry.kind === 'directory') await studio.browse(entry.path)
  else {
    workspacePath.value = entry.path
    fileBrowserOpen.value = false
  }
}
async function importLegacyPlot(event: Event) {
  const input = event.target as HTMLInputElement
  const file = input.files?.[0]
  if (!file || !importRootId.value) return
  try {
    const view = parsePlotView(JSON.parse(await file.text()) as unknown)
    await studio.importLegacyPlot(view, importRootId.value)
    notice.value = t('studio.plotImported')
    importDialogOpen.value = false
  } catch (cause) {
    notice.value = cause instanceof Error ? cause.message : String(cause)
  } finally {
    input.value = ''
  }
}
function openImportDialog() {
  workspaceMenuOpen.value = false
  importRootId.value = ''
  importDialogOpen.value = true
}
watch(() => ui.theme, applyTheme, { immediate: true })
onMounted(async () => {
  await studio.initialize()
  ready.value = true
})
onUnmounted(() => studio.dispose())
</script>

<template>
  <main class="studio-shell">
    <header class="studio-topbar">
      <div class="brand">
        <span class="brand-mark">FR</span><strong>{{ t('studio.title') }}</strong>
      </div>
      <button class="primary" @click="newPlot">{{ t('studio.newPlot') }}</button>
      <input
        v-model="workspacePath"
        data-testid="workspace-path"
        :placeholder="t('studio.workspacePath')"
        :aria-label="t('studio.workspacePath')"
      />
      <button
        :aria-label="t('studio.browseFiles')"
        :title="t('studio.browseFiles')"
        @click="browseWorkspaceFile"
      >
        …
      </button>
      <div class="workspace-menu-wrap">
        <button
          data-testid="workspace-menu-toggle"
          :aria-expanded="workspaceMenuOpen"
          :aria-label="t('studio.workspaceMenu')"
          @click="workspaceMenuOpen = !workspaceMenuOpen"
        >
          {{ t('studio.workspaceMenu') }}
        </button>
        <div v-if="workspaceMenuOpen" class="studio-workspace-menu" role="menu">
          <button role="menuitem" @click="saveFromMenu">
            {{ t('studio.saveWorkspace') }}
          </button>
          <button role="menuitem" @click="loadFromMenu">
            {{ t('studio.loadWorkspace') }}
          </button>
          <button role="menuitem" @click="openImportDialog">{{ t('studio.importPlot') }}</button>
        </div>
      </div>
      <input
        ref="legacyPlotInput"
        class="hidden"
        type="file"
        accept="application/json,.json"
        @change="importLegacyPlot"
      />
      <button
        :aria-label="t(ui.theme === 'dark' ? 'common.light' : 'common.dark')"
        @click="ui.setTheme(ui.theme === 'dark' ? 'light' : 'dark')"
      >
        <Sun v-if="ui.theme === 'dark'" :size="15" /><Moon v-else :size="15" />
      </button>
      <button :aria-label="t('common.language')" @click="toggleLocale">
        <Languages :size="15" />
      </button>
      <span v-if="notice" class="notice">{{ notice }}</span
      ><span class="spacer" />
      <span class="connection" :class="{ ready }"
        >{{ ready ? '●' : '○' }} {{ ready ? t('studio.connected') : t('studio.connecting') }}</span
      >
    </header>
    <div v-if="fileBrowserOpen && studio.listing" class="workspace-file-browser">
      <header>{{ studio.listing.path }}</header>
      <button
        v-for="entry in studio.listing.entries"
        :key="entry.path"
        @click="chooseWorkspaceEntry(entry)"
      >
        {{ entry.kind === 'directory' ? '▸' : '□' }} {{ entry.name }}
      </button>
    </div>
    <div
      v-if="importDialogOpen"
      class="workspace-import-overlay"
      role="presentation"
      @click.self="importDialogOpen = false"
    >
      <section
        data-testid="legacy-plot-import-dialog"
        class="workspace-import-dialog"
        role="dialog"
        aria-modal="true"
        :aria-label="t('studio.importPlot')"
      >
        <header>
          <strong>{{ t('studio.importPlot') }}</strong
          ><button :aria-label="t('common.close')" @click="importDialogOpen = false">×</button>
        </header>
        <label
          >{{ t('studio.chooseRoot') }}
          <select v-model="importRootId" data-testid="legacy-plot-root">
            <option value="">{{ t('studio.chooseRoot') }}</option>
            <option v-for="root in studio.roots" :key="root.id" :value="root.id">
              {{ root.path }}
            </option>
          </select>
        </label>
        <footer>
          <button @click="importDialogOpen = false">{{ t('common.cancel') }}</button
          ><button :disabled="!importRootId" @click="legacyPlotInput?.click()">
            {{ t('studio.chooseLegacyFile') }}
          </button>
        </footer>
      </section>
    </div>
    <div class="studio-body" :style="{ gridTemplateColumns: shellColumns }">
      <nav class="activity-bar" :aria-label="t('studio.title')">
        <button
          :class="{ active: ui.leftPanelOpen }"
          :title="t('studio.resources')"
          @click="ui.setLeftPanelOpen(!ui.leftPanelOpen)"
        >
          <Files :size="17" />
        </button>
        <button
          :class="{ active: ui.rightPanelOpen }"
          :title="t('common.inspector')"
          @click="ui.setRightPanelOpen(!ui.rightPanelOpen)"
        >
          <SlidersHorizontal :size="17" />
        </button>
      </nav>
      <aside v-if="ui.leftPanelOpen" class="resource-pane"><StudioResourceLibrary /></aside>
      <PanelResizeHandle
        v-if="ui.leftPanelOpen"
        side="left"
        :value="ui.leftPanelWidth"
        :min="220"
        :max="480"
        :label="t('layout.resizeLeftPanel')"
        @resize="ui.setLeftPanelWidth($event, false)"
        @resize-end="ui.setLeftPanelWidth($event)"
      />
      <DockviewVue
        class="studio-dock"
        :theme="dockTheme"
        default-tab-component="StudioTab"
        @ready="dockReady"
      >
        <template #watermark
          ><div class="watermark">{{ t('studio.plotEmpty') }}</div></template
        >
      </DockviewVue>
      <PanelResizeHandle
        v-if="ui.rightPanelOpen"
        side="right"
        :value="ui.rightPanelWidth"
        :min="240"
        :max="520"
        :label="t('layout.resizeRightPanel')"
        @resize="ui.setRightPanelWidth($event, false)"
        @resize-end="ui.setRightPanelWidth($event)"
      />
      <StudioActiveInspector
        v-if="ui.rightPanelOpen"
        :key="studio.activeDocumentId ?? 'none'"
        :document-id="studio.activeDocumentId"
        :style="{ width: `${ui.rightPanelWidth}px` }"
      />
    </div>
    <footer class="studio-status">
      <span>{{ t('studio.documents', { count: studio.documents.length }) }}</span
      ><span v-if="studio.dirtyDocuments.length">{{
        t('studio.dirty', { count: studio.dirtyDocuments.length })
      }}</span
      ><span v-if="studio.error" class="error">{{ studio.error }}</span>
    </footer>
    <BaseToastRegion :toasts="ui.toasts" :labels="toastLabels" @dismiss="ui.removeToast" />
    <BaseDialog
      :open="ui.dialog.open"
      :title="dialogConfig.title"
      :description="dialogConfig.description"
      :tone="dialogConfig.tone"
      :confirm-label="t('dialog.confirm')"
      :cancel-label="t('dialog.cancel')"
      @cancel="ui.closeDialog"
      @confirm="confirmDialog"
    />
  </main>
</template>

<style>
@import '../../style.css';
.studio-shell {
  height: 100dvh;
  display: grid;
  grid-template-rows: 46px minmax(0, 1fr) 22px;
  background: var(--shell-bg);
  color: var(--text-primary);
  font:
    12px/1.4 Inter,
    system-ui,
    sans-serif;
}
.studio-topbar {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 0 12px;
  border-bottom: 1px solid var(--border);
  background: var(--panel-bg);
}
.brand {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-right: 10px;
}
.brand-mark {
  display: grid;
  place-items: center;
  width: 24px;
  height: 24px;
  border-radius: 6px;
  background: var(--accent);
  color: white;
  font-size: 10px;
  font-weight: 700;
}
.studio-topbar button {
  display: grid;
  place-items: center;
  min-height: 28px;
  padding: 5px 9px;
  border: 1px solid var(--border);
  border-radius: 5px;
  background: transparent;
  color: var(--text-primary);
  cursor: pointer;
}
.studio-topbar button.primary {
  display: block;
  background: var(--accent);
  border-color: var(--accent);
  color: #fff;
}
.studio-topbar input {
  width: 210px;
  padding: 5px 8px;
  border: 1px solid var(--border);
  border-radius: 5px;
  background: var(--shell-bg);
  color: var(--text-primary);
}
.spacer {
  flex: 1;
}
.connection {
  color: var(--text-muted);
}
.connection.ready {
  color: var(--success);
}
.notice {
  color: var(--accent);
}
.studio-body {
  min-height: 0;
  display: grid;
}
.activity-bar {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 5px;
  padding: 6px 3px;
  border-right: 1px solid var(--border);
  background: var(--panel-bg);
}
.activity-bar button {
  display: grid;
  place-items: center;
  width: 30px;
  height: 30px;
  border: 0;
  border-radius: 5px;
  background: transparent;
  color: var(--text-muted);
  cursor: pointer;
}
.activity-bar button.active {
  color: var(--accent);
  background: color-mix(in srgb, var(--accent) 12%, transparent);
}
.resource-pane {
  min-width: 0;
  overflow: auto;
  border-right: 1px solid var(--border);
  background: var(--panel-bg);
}
.studio-dock {
  height: 100%;
  min-width: 0;
}
.watermark {
  color: var(--text-muted);
  font-size: 13px;
}
.studio-status {
  display: flex;
  align-items: center;
  gap: 16px;
  padding: 0 9px;
  border-top: 1px solid var(--border);
  color: var(--text-muted);
  font-size: 10px;
}
.error {
  color: var(--danger);
}
.workspace-file-browser {
  position: absolute;
  top: 48px;
  left: 40%;
  z-index: 10;
  display: flex;
  max-height: 55vh;
  min-width: 320px;
  flex-direction: column;
  overflow: auto;
  border: 1px solid var(--border);
  border-radius: 7px;
  background: var(--panel-bg);
  padding: 8px;
  box-shadow: 0 12px 30px #0003;
}
.workspace-file-browser header {
  padding: 5px;
  color: var(--text-muted);
}
.workspace-file-browser button {
  text-align: left;
  padding: 5px;
}
.workspace-menu-wrap {
  position: relative;
  z-index: 60;
}
.studio-workspace-menu {
  position: absolute;
  top: 34px;
  left: 0;
  z-index: 20;
  display: flex;
  min-width: 170px;
  flex-direction: column;
  padding: 5px;
  border: 1px solid var(--border);
  border-radius: 6px;
  background: var(--panel-bg);
  box-shadow: 0 8px 20px #0003;
}
.studio-workspace-menu button {
  justify-content: flex-start;
  text-align: left;
  border: 0;
}
.workspace-import-overlay {
  position: fixed;
  inset: 0;
  z-index: 30;
  display: grid;
  place-items: center;
  background: #0005;
}
.workspace-import-dialog {
  display: flex;
  width: min(440px, calc(100vw - 32px));
  flex-direction: column;
  gap: 16px;
  padding: 16px;
  border: 1px solid var(--border);
  border-radius: 8px;
  background: var(--panel-bg);
  box-shadow: 0 16px 40px #0004;
}
.workspace-import-dialog header,
.workspace-import-dialog footer {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}
.workspace-import-dialog label {
  display: flex;
  flex-direction: column;
  gap: 6px;
}
.workspace-import-dialog select {
  padding: 7px;
  border: 1px solid var(--border);
  border-radius: 5px;
  background: var(--shell-bg);
  color: var(--text-primary);
}
.studio-shell .workspace-menu-anchor {
  position: relative;
  z-index: 120;
}
.studio-shell .workspace-popover {
  z-index: 130;
}
</style>
