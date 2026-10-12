<script setup lang="ts">
import {
  computed,
  markRaw,
  onMounted,
  onUnmounted,
  provide,
  ref,
  shallowRef,
  useTemplateRef,
  watch,
} from 'vue'
import type * as Monaco from 'monaco-editor'
import { useI18n } from 'vue-i18n'
import { useStudioStore } from '@/stores/studioStore'
import { useUiStore } from '@/stores/uiStore'
import StudioPlotDocument from './StudioPlotDocument.vue'
import StudioModelDocument from './StudioModelDocument.vue'
import {
  getScriptFiles,
  getScriptTypes,
  readScriptFile,
  saveScriptFile,
  runScript,
} from '@/api/client'
import { documentContextKey } from '@/composables/documentContext'
import { acquireScriptModel, saveScriptModel } from '@/composables/scriptModelDrafts'
import {
  dirtyScriptResources,
  scriptDependencyResourceIds,
  type ScriptResourceSource,
  type TypeScriptPreprocessor,
} from '@/utils/scriptDependencies'

const props = defineProps<{ params: { params: { documentId: string } } }>()
const documentId = props.params.params.documentId
provide(documentContextKey, documentId)
const studio = useStudioStore()
const ui = useUiStore()
const { t } = useI18n()
const document = computed(() => studio.documents.find((item) => item.id === documentId))
const scriptText = ref('')
const scriptId = ref('')
const entryScriptId = ref('')
const scriptFiles = ref<string[]>([])
const runDependencyIds = ref<string[]>([])
const readonlyFiles = ref(new Set<string>())
const revision = ref('')
const conflict = ref('')
const running = ref(false)
const output = ref('')
const editorHost = useTemplateRef<HTMLDivElement>('editorHost')
const editor = shallowRef<Monaco.editor.IStandaloneCodeEditor | null>(null)
const monacoApi = shallowRef<typeof Monaco | null>(null)
const scriptModels = new Map<string, Monaco.editor.ITextModel>()
const scriptRevisions = new Map<string, string>()
const contentListeners = new Map<string, Monaco.IDisposable>()
const scriptContents = new Map<string, string>()
const claimedScriptFiles = new Set<string>()
const typescriptApi = shallowRef<TypeScriptPreprocessor | null>(null)
let disposed = false
const scriptResourceId = computed(() =>
  document.value?.kind === 'script' ? document.value.resourceId : '',
)
const externalChanged = computed(() => studio.changedScriptIds.has(scriptId.value))
onMounted(async () => {
  if (document.value?.kind === 'script') {
    const files = await getScriptFiles(document.value.resourceId)
    if (disposed) return
    scriptFiles.value = files.files
    entryScriptId.value = files.entry ?? document.value.resourceId
    scriptId.value = files.files.includes(document.value.resourceId)
      ? document.value.resourceId
      : (files.entry ?? files.files[0] ?? '')
    monacoApi.value = (await import('@/composables/scriptEditor')).monaco
    typescriptApi.value = await import('typescript')
    const monaco = monacoApi.value
    const types = await getScriptTypes()
    monaco.typescript.typescriptDefaults.addExtraLib(
      types,
      'file:///node_modules/@types/flyruler-studio/plot-api.d.ts',
    )
    for (const id of files.files) {
      const file = await readScriptFile(id)
      if (disposed) return
      const resource = studio.resources.find((item) => item.id === id)
      if (!resource) continue
      const uri = monaco.Uri.from({
        scheme: 'file',
        path: `/flyruler-studio/${resource.rootId}/${resource.relativePath}`,
      })
      const model =
        monaco.editor.getModel(uri) ?? monaco.editor.createModel(file.content, 'typescript', uri)
      scriptModels.set(id, model)
      scriptContents.set(id, file.content)
      scriptRevisions.set(id, file.revision)
      if (file.readonly) readonlyFiles.value = new Set([...readonlyFiles.value, id])
    }
    const sources: ScriptResourceSource[] = files.files.flatMap((id) => {
      const resource = studio.resources.find((item) => item.id === id)
      const content = scriptContents.get(id)
      return resource && content !== undefined
        ? [{ id, rootId: resource.rootId, relativePath: resource.relativePath, content }]
        : []
    })
    runDependencyIds.value = scriptDependencyResourceIds(
      typescriptApi.value,
      entryScriptId.value,
      sources,
    )
    claimScriptFile(scriptId.value)
    scriptText.value = scriptModels.get(scriptId.value)?.getValue() ?? ''
    revision.value = scriptRevisions.get(scriptId.value) ?? ''
    if (editorHost.value && scriptModels.has(scriptId.value)) {
      editor.value = markRaw(
        monaco.editor.create(editorHost.value, {
          model: scriptModels.get(scriptId.value),
          automaticLayout: true,
          editContext: false,
          fontSize: 13,
          minimap: { enabled: false },
          scrollBeyondLastLine: false,
          padding: { top: 10 },
          theme: ui.theme === 'dark' ? 'vs-dark' : 'vs',
          readOnly: readonlyFiles.value.has(scriptId.value),
        }),
      )
      editor.value.addCommand(monaco.KeyMod.CtrlCmd | monaco.KeyCode.KeyS, () => {
        void saveScript()
      })
    }
  }
})
onUnmounted(() => {
  disposed = true
  editor.value?.dispose()
  contentListeners.forEach((listener) => listener.dispose())
})
watch(
  () => ui.theme,
  (theme) => monacoApi.value?.editor.setTheme(theme === 'dark' ? 'vs-dark' : 'vs'),
  { immediate: true },
)
function selectScriptFile(id: string) {
  claimScriptFile(id)
  scriptId.value = id
  scriptText.value = scriptModels.get(id)?.getValue() ?? ''
  revision.value = scriptRevisions.get(id) ?? ''
  editor.value?.setModel(scriptModels.get(id) ?? null)
  editor.value?.updateOptions({ readOnly: readonlyFiles.value.has(id) })
}
function claimScriptFile(id: string) {
  if (claimedScriptFiles.has(id)) return
  const model = scriptModels.get(id)
  const content = scriptContents.get(id)
  if (!model || content === undefined) return
  acquireScriptModel(id, documentId, model, content)
  claimedScriptFiles.add(id)
  contentListeners.set(
    id,
    model.onDidChangeContent(() => studio.markScriptDirty(id, true)),
  )
}
function refreshRunDependencies() {
  if (!typescriptApi.value) return
  const sources: ScriptResourceSource[] = scriptFiles.value.flatMap((id) => {
    const resource = studio.resources.find((item) => item.id === id)
    const content = scriptContents.get(id)
    return resource && content !== undefined
      ? [{ id, rootId: resource.rootId, relativePath: resource.relativePath, content }]
      : []
  })
  runDependencyIds.value = scriptDependencyResourceIds(
    typescriptApi.value,
    entryScriptId.value,
    sources,
  )
}
async function saveScript() {
  if (!scriptId.value || readonlyFiles.value.has(scriptId.value)) return false
  const content = scriptModels.get(scriptId.value)?.getValue() ?? scriptText.value
  try {
    const saved = await saveScriptFile(scriptId.value, content, revision.value)
    revision.value = saved.revision
    scriptRevisions.set(scriptId.value, saved.revision)
    scriptContents.set(scriptId.value, content)
    saveScriptModel(scriptId.value, content)
    refreshRunDependencies()
    conflict.value = ''
    studio.markScriptDirty(scriptId.value, false)
    studio.clearScriptChanged(scriptId.value)
    return true
  } catch (cause) {
    conflict.value = cause instanceof Error ? cause.message : String(cause)
    return false
  }
}
async function reloadScript() {
  if (studio.isScriptDirty(scriptId.value) && !window.confirm(t('studio.reloadScriptConfirm')))
    return
  const file = await readScriptFile(scriptId.value)
  scriptContents.set(scriptId.value, file.content)
  saveScriptModel(scriptId.value, file.content)
  scriptModels.get(scriptId.value)?.setValue(file.content)
  scriptText.value = file.content
  revision.value = file.revision
  scriptRevisions.set(scriptId.value, file.revision)
  conflict.value = ''
  studio.markScriptDirty(scriptId.value, false)
  studio.clearScriptChanged(scriptId.value)
  refreshRunDependencies()
}
async function executeScript() {
  if (!entryScriptId.value || running.value) return
  if (
    dirtyScriptResources(runDependencyIds.value, studio.isScriptDirty).length &&
    !window.confirm(t('studio.runSavedConfirm'))
  )
    return
  const target = studio.documents.find(
    (item) => item.kind === 'plot' && item.scriptId === scriptResourceId.value,
  )
  if (target?.kind === 'plot' && target.dirty && !window.confirm(t('studio.unsavedReplace'))) return
  running.value = true
  try {
    const result = await runScript(scriptResourceId.value)
    output.value = [
      result.stdout,
      result.stderr,
      result.timeout ? t('studio.scriptTimedOut') : undefined,
      result.exitCode !== undefined && result.exitCode !== 0
        ? t('studio.scriptExitCode', { code: result.exitCode })
        : undefined,
    ]
      .filter(Boolean)
      .join('\n')
    if (result.result) {
      studio.applyScriptResult(scriptResourceId.value, result.result.view, true)
    }
  } catch (cause) {
    output.value = cause instanceof Error ? cause.message : String(cause)
  } finally {
    running.value = false
  }
}
function openScriptResource(id: string) {
  const resource = studio.resources.find((item) => item.id === id && item.kind === 'script')
  if (resource) studio.openResource(resource)
}
function clearOutput() {
  output.value = ''
}
</script>

<template>
  <StudioPlotDocument
    v-if="document?.kind === 'plot'"
    :document-id="document.id"
    @create-page="studio.createPlot($event)"
  />
  <StudioModelDocument v-else-if="document?.kind === 'model'" :document-id="document.id" />
  <section
    v-else-if="document?.kind === 'script'"
    class="script-document"
    data-testid="studio-document"
    :data-document-id="document.id"
  >
    <header>
      <strong>{{ document.title }}</strong>
      <div>
        <button :disabled="readonlyFiles.has(scriptId)" @click="saveScript">
          {{ t('studio.saveScript') }}</button
        ><button :disabled="running || !entryScriptId" @click="executeScript">
          {{ running ? t('studio.running') : t('studio.runScript') }}</button
        ><button v-if="output" :aria-label="t('common.clear')" @click="clearOutput">
          {{ t('common.clear') }}
        </button>
      </div>
    </header>
    <nav v-if="scriptFiles.length > 1" class="script-files">
      <div
        v-for="id in scriptFiles"
        :key="id"
        class="script-file-tab"
        :class="{ active: scriptId === id }"
      >
        <button @click="selectScriptFile(id)">
          {{ studio.resources.find((resource) => resource.id === id)?.relativePath ?? id
          }}<span v-if="studio.isScriptDirty(id)"> •</span
          ><span v-if="readonlyFiles.has(id)"> 🔒</span>
        </button>
        <button
          :aria-label="t('studio.openScriptDocument')"
          :title="t('studio.openScriptDocument')"
          @click="openScriptResource(id)"
        >
          ↗
        </button>
      </div>
    </nav>
    <p v-if="externalChanged" class="external-change" role="status">
      {{ t('studio.scriptChanged') }}
      <button @click="reloadScript">{{ t('studio.reloadScript') }}</button>
    </p>
    <div ref="editorHost" class="script-editor" />
    <p v-if="readonlyFiles.has(scriptId)" class="script-note">{{ t('studio.readonlyScript') }}</p>
    <p v-if="conflict" role="alert">{{ t('studio.scriptSaveConflict', { detail: conflict }) }}</p>
    <pre v-if="output" class="script-output">{{ output }}</pre>
  </section>
</template>

<style scoped>
.script-document {
  height: 100%;
  overflow: auto;
  color: var(--text-primary);
  display: flex;
  flex-direction: column;
}
.script-document header {
  display: flex;
  justify-content: space-between;
  padding: 10px;
  border-bottom: 1px solid var(--border);
}
.script-editor {
  flex: 1;
  min-height: 200px;
}
.script-output {
  max-height: 180px;
  overflow: auto;
  padding: 8px;
  background: var(--shell-bg);
}
.script-document button {
  padding: 5px 10px;
}
.script-files {
  display: flex;
  overflow: auto;
  border-bottom: 1px solid var(--border);
}
.script-file-tab {
  display: flex;
  flex: none;
  border-right: 1px solid var(--border);
}
.script-file-tab.active {
  color: var(--accent);
}
.script-note {
  padding: 5px 10px;
  color: var(--text-muted);
}
</style>
