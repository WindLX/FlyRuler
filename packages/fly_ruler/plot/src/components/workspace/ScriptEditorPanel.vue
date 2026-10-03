<script setup lang="ts">
import { computed, onMounted, onBeforeUnmount, shallowRef, useTemplateRef, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import {
  Save,
  Play,
  Maximize2,
  Minimize2,
  X,
  LockKeyhole,
  FileCode2,
  Terminal,
  SaveAll,
  Trash2,
  ChevronRight,
} from 'lucide-vue-next'
import { BaseButton } from '@ui'
import { useScriptStore } from '@/stores/scriptStore'
import { useUiStore } from '@/stores/uiStore'
import type * as Monaco from 'monaco-editor'

const scripts = useScriptStore()
const ui = useUiStore()
const { t } = useI18n()
const host = useTemplateRef<HTMLElement>('editorHost')
const compare = shallowRef(false)
const showLogs = computed({
  get: () => scripts.panelTab === 'logs',
  set: (value) => {
    scripts.panelTab = value ? 'logs' : 'code'
  },
})
const hasLogs = computed(() =>
  Boolean(scripts.error || scripts.outcome?.stdout || scripts.outcome?.stderr),
)
function clearLogs() {
  scripts.error = ''
  scripts.outcome = null
}

let api: typeof Monaco | undefined
let editor: Monaco.editor.IStandaloneCodeEditor | undefined
let diff: Monaco.editor.IStandaloneDiffEditor | undefined
let diskModel: Monaco.editor.ITextModel | undefined
const models = new Map<string, Monaco.editor.ITextModel>()
const listeners = new Map<string, Monaco.IDisposable>()
let syncing = false

async function updateEditor() {
  if (!scripts.open || !host.value) return
  if (!api) api = (await import('@/composables/scriptEditor')).monaco
  if (!host.value) return
  const monaco = api
  for (const [id, model] of models) {
    if (!scripts.documents[id]) {
      listeners.get(id)?.dispose()
      listeners.delete(id)
      model.dispose()
      models.delete(id)
    }
  }
  for (const file of Object.values(scripts.documents)) {
    let model = models.get(file.id)
    if (model && (model.uri.scheme === 'deleted-draft') !== Boolean(file.deleted)) {
      listeners.get(file.id)?.dispose()
      model.dispose()
      models.delete(file.id)
      model = undefined
    }
    if (!model) {
      model = monaco.editor.createModel(
        file.draft,
        file.deleted ? 'plaintext' : 'typescript',
        monaco.Uri.parse(`${file.deleted ? 'deleted-draft' : 'file'}:///plot-script/${file.id}`),
      )
      const id = file.id
      const created = model
      listeners.set(
        file.id,
        model.onDidChangeContent(() => {
          const document = scripts.documents[id]
          if (!syncing && document && !document.readonly) document.draft = created.getValue()
        }),
      )
      models.set(id, model)
    } else if (model.getValue() !== file.draft) {
      syncing = true
      model.pushEditOperations(
        [],
        [{ range: model.getFullModelRange(), text: file.draft }],
        () => null,
      )
      syncing = false
    }
  }
  if (!editor) {
    editor = monaco.editor.create(host.value, {
      automaticLayout: true,
      editContext: false,
      fontSize: 13,
      minimap: { enabled: false },
      scrollBeyondLastLine: false,
      padding: { top: 10 },
      theme: ui.theme === 'dark' ? 'vs-dark' : 'vs',
    })
    editor.addCommand(monaco.KeyMod.CtrlCmd | monaco.KeyCode.KeyS, () => void save())
  }
  const file = scripts.active
  editor.setModel(file ? models.get(file.id)! : null)
  editor.updateOptions({ readOnly: !file || file.readonly })
}
function selectFile(id: string) {
  scripts.activeId = id
  compare.value = false
}
function reloadDisk() {
  if (scripts.activeId) scripts.reload(scripts.activeId)
  compare.value = false
}
async function save(overwrite = false) {
  if (!scripts.activeId) return
  try {
    await scripts.save(scripts.activeId, overwrite)
    compare.value = false
  } catch (cause) {
    ui.pushToast({ title: cause instanceof Error ? cause.message : String(cause), tone: 'danger' })
  }
}
watch(
  () => [
    scripts.open,
    scripts.activeId,
    ...Object.values(scripts.documents).map((file) => `${file.id}:${file.content}:${file.deleted}`),
  ],
  updateEditor,
  { flush: 'post' },
)
watch(
  () => ui.theme,
  (theme) => api?.editor.setTheme(theme === 'dark' ? 'vs-dark' : 'vs'),
)
const diffHost = useTemplateRef<HTMLElement>('diffHost')
watch(
  () => [compare.value, showLogs.value, scripts.active?.external?.revision, scripts.activeId],
  async () => {
    diff?.dispose()
    diskModel?.dispose()
    diff = undefined
    diskModel = undefined
    if (!compare.value || !diffHost.value || !api || !scripts.active?.external) return
    diskModel = api.editor.createModel(scripts.active.external.content, 'typescript')
    diff = api.editor.createDiffEditor(diffHost.value, {
      automaticLayout: true,
      editContext: false,
      readOnly: true,
      minimap: { enabled: false },
    })
    diff.setModel({ original: diskModel, modified: models.get(scripts.active.id)! })
  },
  { flush: 'post' },
)

onMounted(updateEditor)
onBeforeUnmount(() => {
  listeners.forEach((item) => item.dispose())
  editor?.dispose()
  diff?.dispose()
  diskModel?.dispose()
  models.forEach((model) => model.dispose())
})
</script>

<template>
  <section
    v-show="scripts.open"
    class="script-panel"
    :class="{ 'script-maximized': scripts.maximized }"
    :style="{ height: `${scripts.height}px` }"
    data-testid="script-editor"
  >
    <header class="workbench-heading">
      <button class="panel-tab" :class="{ active: !showLogs }" @click="showLogs = false">
        <FileCode2 :size="14" />{{ t('workbench.script') }}
      </button>
      <button class="panel-tab" :class="{ active: showLogs }" @click="showLogs = true">
        <Terminal :size="14" />{{ t('workbench.logs') }}
      </button>
      <span class="flex-1" />
      <BaseButton
        v-if="!showLogs"
        size="sm"
        :disabled="scripts.busy || !scripts.active || scripts.active.readonly"
        @click="save()"
        ><Save :size="13" />{{ t('workbench.save') }}</BaseButton
      >
      <BaseButton size="sm" :disabled="scripts.busy || !scripts.entry" @click="scripts.run()"
        ><Play :size="13" />{{ t('workbench.rerun') }}</BaseButton
      >
      <BaseButton
        v-if="!showLogs"
        size="sm"
        tone="primary"
        :disabled="scripts.busy || !scripts.entry"
        @click="scripts.run(true)"
        ><SaveAll :size="14" />{{ t('workbench.saveRun') }}</BaseButton
      >
      <BaseButton
        v-if="showLogs"
        size="sm"
        icon-only
        :title="t('common.clear')"
        :aria-label="t('common.clear')"
        @click="clearLogs"
        ><Trash2 :size="14"
      /></BaseButton>
      <BaseButton
        size="sm"
        icon-only
        :title="scripts.maximized ? t('workbench.restore') : t('workbench.maximize')"
        :aria-label="scripts.maximized ? t('workbench.restore') : t('workbench.maximize')"
        @click="scripts.maximized = !scripts.maximized"
        ><Minimize2 v-if="scripts.maximized" :size="13" /><Maximize2 v-else :size="13"
      /></BaseButton>
      <BaseButton size="sm" icon-only :title="t('common.close')" @click="scripts.open = false"
        ><X :size="13"
      /></BaseButton>
    </header>
    <div v-show="!showLogs" class="script-files">
      <button
        v-for="file in scripts.documents"
        :key="file.id"
        class="panel-tab"
        :class="{ active: scripts.activeId === file.id }"
        @click="selectFile(file.id)"
      >
        <FileCode2 :size="14" />{{ file.id }}{{ file.draft !== file.content ? ' •' : ''
        }}<LockKeyhole v-if="file.readonly" :size="12" class="ml-1 inline-block" />
      </button>
    </div>
    <div
      v-if="(scripts.active?.external || scripts.active?.deleted) && !showLogs"
      class="script-conflict"
      role="status"
    >
      <span>{{
        scripts.active?.deleted
          ? t('workbench.deletedScript', { id: scripts.active.id })
          : t('workbench.conflict')
      }}</span>
      <BaseButton v-if="scripts.active?.external" size="sm" @click="compare = !compare">{{
        t('workbench.compare')
      }}</BaseButton>
      <BaseButton v-if="scripts.active?.external" size="sm" @click="reloadDisk()">{{
        t('workbench.reloadDisk')
      }}</BaseButton>
      <BaseButton v-if="scripts.active?.external" size="sm" tone="danger" @click="save(true)">{{
        t('workbench.overwrite')
      }}</BaseButton>
      <BaseButton
        v-if="scripts.active?.deleted"
        size="sm"
        tone="danger"
        @click="scripts.discardDeleted(scripts.active.id)"
        >{{ t('workbench.discardDraft') }}</BaseButton
      >
    </div>
    <div v-show="!showLogs && !compare" ref="editorHost" class="min-h-0 flex-1" />
    <div v-if="compare && !showLogs" ref="diffHost" class="min-h-0 flex-1" />
    <div v-if="showLogs && scripts.outcome" class="script-log-status">
      <span>{{ t('script.exitCode') }}: {{ scripts.outcome.exitCode ?? '—' }}</span
      ><span>{{ t('script.duration') }}: {{ scripts.outcome.durationMs ?? '—' }} ms</span>
    </div>
    <div v-if="showLogs" class="console-output">
      <div
        v-if="scripts.error && scripts.error !== scripts.outcome?.stderr"
        class="console-line console-error"
      >
        <span class="console-channel">error</span>
        <pre>{{ scripts.error }}</pre>
      </div>
      <div v-if="scripts.outcome?.stdout" class="console-line">
        <span class="console-channel">stdout</span>
        <pre>{{ scripts.outcome.stdout }}</pre>
      </div>
      <div v-if="scripts.outcome?.stderr" class="console-line console-error">
        <span class="console-channel">stderr</span>
        <pre>{{ scripts.outcome.stderr }}</pre>
      </div>
      <div v-if="!hasLogs" class="console-empty">{{ t('workbench.noLogs') }}</div>
      <div class="console-prompt"><ChevronRight :size="14" /><span>fr-plot</span></div>
    </div>
    <div v-if="!scripts.entry" class="px-3 py-2">{{ t('workbench.noScript') }}</div>
  </section>
</template>
