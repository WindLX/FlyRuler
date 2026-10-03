/** 全局脚本草稿与运行状态；UI 面板只是此工作区的视图。 */
import { computed, ref, shallowRef } from 'vue'
import { defineStore } from 'pinia'
import {
  getScriptFiles,
  readScriptFile,
  saveScriptFile,
  runScript,
  getStartupScript,
  type ScriptFile,
  type ScriptRunOutcome,
} from '@/api/client'
import { usePlotView } from '@/composables/usePlotView'
import { useUiStore } from './uiStore'
import { translate } from '@/i18n'

export interface ScriptDocument extends ScriptFile {
  draft: string
  external?: ScriptFile
  deleted?: boolean
}
export const useScriptStore = defineStore('scriptWorkspace', () => {
  const documents = ref<Record<string, ScriptDocument>>({})
  const entry = shallowRef<string | null>(null)
  const activeId = shallowRef<string | null>(null)
  const open = shallowRef(false)
  const panelTab = shallowRef<'code' | 'logs'>('code')
  const maximized = shallowRef(false)
  const height = shallowRef(340)
  const busy = shallowRef(false)
  const changed = shallowRef(false)
  const error = shallowRef('')
  const outcome = ref<ScriptRunOutcome | null>(null)
  const active = computed(() => (activeId.value ? documents.value[activeId.value] : undefined))
  const dirty = computed(() =>
    Object.values(documents.value).some((file) => file.draft !== file.content),
  )
  const { applyView } = usePlotView()
  const ui = useUiStore()
  let fileQueue = Promise.resolve()
  function enqueue<T>(action: () => Promise<T>): Promise<T> {
    const task = fileQueue.then(action)
    fileQueue = task.then(
      () => undefined,
      () => undefined,
    )
    return task
  }

  async function reconcile() {
    const before = Object.values(documents.value)
      .filter((file) => !file.deleted)
      .map((file) => `${file.id}:${file.revision}`)
      .sort()
      .join('|')
    const wasInitialized = entry.value !== null
    const result = await getScriptFiles()
    entry.value = result.entry
    const fetched = await Promise.all(result.files.map(readScriptFile))
    for (const file of fetched) {
      if (documents.value[file.id] && documents.value[file.id]!.revision !== file.revision)
        changed.value = true
      const existing = documents.value[file.id]
      if (existing) existing.deleted = false
      if (existing && existing.draft !== existing.content) {
        if (existing.revision !== file.revision) existing.external = file
        else existing.external = undefined
      } else {
        documents.value[file.id] = { ...file, draft: file.content }
      }
    }
    for (const id of Object.keys(documents.value)) {
      if (!result.files.includes(id)) {
        if (documents.value[id]!.draft !== documents.value[id]!.content) {
          documents.value[id]!.deleted = true
          error.value = translate('workbench.deletedScript', { id })
        } else delete documents.value[id]
      }
    }
    const after = fetched
      .map((file) => `${file.id}:${file.revision}`)
      .sort()
      .join('|')
    if (wasInitialized && before !== after) changed.value = true
    if (!activeId.value || !documents.value[activeId.value]) activeId.value = result.entry
  }
  function refresh() {
    return enqueue(reconcile).catch((cause: unknown) => {
      error.value = cause instanceof Error ? cause.message : String(cause)
    })
  }
  async function initialize() {
    await refresh()
    const startup = await getStartupScript()
    outcome.value = startup
    if (startup.error) error.value = startup.error
  }
  function reload(id: string) {
    const file = documents.value[id]
    if (file?.external) documents.value[id] = { ...file.external, draft: file.external.content }
  }
  async function saveDocument(id: string, overwrite = false) {
    const file = documents.value[id]
    if (!file || file.readonly) return
    if (file.deleted) throw new Error(translate('workbench.deletedScript', { id }))
    try {
      const revision = overwrite && file.external ? file.external.revision : file.revision
      const saved = await saveScriptFile(id, file.draft, revision)
      // 请求期间继续输入的草稿也保留。
      documents.value[id] = { ...saved, draft: file.draft }
      changed.value = true
      error.value = ''
    } catch (cause) {
      error.value = cause instanceof Error ? cause.message : String(cause)
      const disk = await readScriptFile(id)
      if (disk.revision !== file.revision) file.external = disk
      throw cause
    }
  }
  function save(id: string, overwrite = false) {
    return enqueue(() => saveDocument(id, overwrite))
  }
  function discardDeleted(id: string) {
    if (!documents.value[id]?.deleted) return
    delete documents.value[id]
    activeId.value = documents.value[entry.value ?? '']
      ? entry.value
      : (Object.keys(documents.value)[0] ?? null)
    error.value = ''
  }
  async function run(saveAll = false) {
    if (!entry.value || busy.value) return
    busy.value = true
    error.value = ''
    try {
      if (saveAll) {
        for (const file of Object.values(documents.value)) {
          if (file.draft !== file.content) await save(file.id)
        }
      }
      const revisions = Object.values(documents.value)
        .map((file) => file.revision)
        .join(':')
      const result = await runScript()
      outcome.value = result
      if (result.result) {
        await applyView(result.result)
        changed.value =
          revisions !==
          Object.values(documents.value)
            .map((file) => file.revision)
            .join(':')
      } else error.value = result.stderr || translate('script.runFailed')
    } catch (cause) {
      error.value = cause instanceof Error ? cause.message : String(cause)
    } finally {
      busy.value = false
    }
    if (error.value) ui.pushToast({ title: error.value, tone: 'danger' })
  }
  return {
    documents,
    panelTab,
    entry,
    activeId,
    active,
    open,
    maximized,
    height,
    busy,
    changed,
    error,
    outcome,
    dirty,
    initialize,
    refresh,
    save,
    reload,
    discardDeleted,
    run,
  }
})
