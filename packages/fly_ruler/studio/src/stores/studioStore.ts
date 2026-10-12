import { defineStore } from 'pinia'
import { computed, ref, shallowRef } from 'vue'
import type { DockviewApi, DockviewReadyEvent } from 'dockview-vue'
import type {
  DirectoryListing,
  ResourceCatalog,
  ResourceRoot,
  StudioDocument,
  StudioResource,
  StudioWorkspace,
} from '@/types/studio'
import { translate } from '@/i18n'
import type { PlotResult, PlotView } from '@/types'
import {
  discardScriptDocumentModels,
  scriptResourcesOwnedBy,
} from '@/composables/scriptModelDrafts'
import { resourceDisplayPath } from '@/utils/resourceLabels'

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`/api${path}`, {
    headers: { 'Content-Type': 'application/json', ...init?.headers },
    ...init,
  })
  if (!response.ok) {
    const body = (await response.json().catch(() => ({}))) as { detail?: string }
    throw new Error(body.detail ?? `Request failed: ${response.status}`)
  }
  return (await response.json()) as T
}

export const useStudioStore = defineStore('studio', () => {
  const roots = ref<ResourceRoot[]>([])
  const resources = ref<StudioResource[]>([])
  const documents = ref<StudioDocument[]>([])
  const activeDocumentId = ref<string | null>(null)
  const sourceDocumentId = ref<string | null>(null)
  const selectedSourceId = ref<string | null>(null)
  const selectedSourceDocumentId = ref<string | null>(null)
  const dirtyScriptIds = ref(new Set<string>())
  const changedScriptIds = ref(new Set<string>())
  const changedSourceIds = ref<string[]>([])
  const catalogRevision = ref(0)
  const listing = shallowRef<DirectoryListing | null>(null)
  const busy = ref(false)
  const initialized = ref(false)
  const error = ref<string | null>(null)
  const api = shallowRef<DockviewApi | null>(null)
  const savedLayout = shallowRef<Record<string, unknown> | null>(null)
  const dirtyDocuments = computed(() =>
    documents.value.filter((doc) => doc.kind === 'plot' && doc.dirty),
  )
  let persistTimer: ReturnType<typeof setTimeout> | undefined
  let eventSource: EventSource | undefined
  let layoutRestored = false
  let restoringLayout = false

  function updateDocument(document: StudioDocument) {
    documents.value = documents.value.map((item) => (item.id === document.id ? document : item))
    scheduleSave()
  }
  function scheduleSave() {
    clearTimeout(persistTimer)
    persistTimer = setTimeout(() => {
      void saveAutosave()
    }, 500)
  }
  function snapshot(): StudioWorkspace {
    return {
      version: 1,
      roots: roots.value,
      resources: resources.value.map(({ id, rootId, relativePath, kind, name }) => ({
        id,
        rootId,
        relativePath,
        kind,
        name,
      })),
      documents: documents.value,
      layout: (api.value?.toJSON() ?? null) as unknown as Record<string, unknown> | null,
      activeDocumentId: activeDocumentId.value,
    }
  }
  async function saveAutosave() {
    await request('/workspace', { method: 'PUT', body: JSON.stringify(snapshot()) })
  }
  async function initialize() {
    busy.value = true
    try {
      const catalog = await request<ResourceCatalog>('/resources')
      roots.value = catalog.roots
      resources.value = catalog.resources
      const loaded = await request<{ workspace: StudioWorkspace | null; warnings: string[] }>(
        '/workspace',
      )
      if (loaded.workspace) {
        roots.value = loaded.workspace.roots
        documents.value = loaded.workspace.documents
        activeDocumentId.value = loaded.workspace.activeDocumentId
        savedLayout.value = loaded.workspace.layout
        const restored = await request<ResourceCatalog>('/resources')
        roots.value = restored.roots
        resources.value = restored.resources
      }
      eventSource = new EventSource('/api/events')
      const handleServerEvent = (event: Event, eventName = 'message') => {
        const message = event as MessageEvent<string>
        const update = JSON.parse(message.data) as { type?: string; sources?: string[] }
        const type = update.type ?? eventName
        if (type === 'resourcesChanged') void refreshResources()
        if (type === 'catalogChanged') {
          changedSourceIds.value = update.sources ?? []
          catalogRevision.value++
        }
        if (type === 'scriptChanged')
          changedScriptIds.value = new Set([...changedScriptIds.value, ...(update.sources ?? [])])
      }
      eventSource.addEventListener('message', handleServerEvent)
      eventSource.addEventListener('resourcesChanged', (event) =>
        handleServerEvent(event, 'resourcesChanged'),
      )
      eventSource.addEventListener('catalogChanged', (event) =>
        handleServerEvent(event, 'catalogChanged'),
      )
      eventSource.addEventListener('scriptChanged', (event) =>
        handleServerEvent(event, 'scriptChanged'),
      )
    } catch (cause) {
      error.value = cause instanceof Error ? cause.message : String(cause)
    } finally {
      busy.value = false
      initialized.value = true
    }
    if (api.value) restoreInitialLayout()
  }
  async function browse(path: string) {
    listing.value = await request(`/browse?path=${encodeURIComponent(path)}`)
  }
  async function refreshResources() {
    const catalog = await request<ResourceCatalog>('/resources')
    roots.value = catalog.roots
    resources.value = catalog.resources
    catalogRevision.value++
  }
  async function addRoots(paths: string[]) {
    const catalog = await request<ResourceCatalog>('/resources', {
      method: 'POST',
      body: JSON.stringify({ paths }),
    })
    roots.value = catalog.roots
    resources.value = catalog.resources
    catalogRevision.value++
    scheduleSave()
  }
  async function relocateRoot(rootId: string, path: string) {
    const catalog = await request<ResourceCatalog>(`/resources/${encodeURIComponent(rootId)}`, {
      method: 'PATCH',
      body: JSON.stringify({ path }),
    })
    roots.value = catalog.roots
    resources.value = catalog.resources
    catalogRevision.value++
    scheduleSave()
  }
  async function removeRoot(id: string) {
    await request(`/resources/${encodeURIComponent(id)}`, { method: 'DELETE' })
    roots.value = roots.value.filter((root) => root.id !== id)
    resources.value = resources.value.filter((resource) => resource.rootId !== id)
    catalogRevision.value++
    scheduleSave()
  }
  function setDockview(event: DockviewReadyEvent) {
    api.value = event.api
    if (initialized.value) restoreInitialLayout()
    event.api.onDidActivePanelChange((change) => {
      if (restoringLayout) return
      activeDocumentId.value = change.panel?.id ?? null
      const active = documents.value.find((doc) => doc.id === activeDocumentId.value)
      if (active?.kind === 'plot') sourceDocumentId.value = active.id
      scheduleSave()
    })
    event.api.onDidRemovePanel((panel) => {
      if (restoringLayout) return
      const doc = documents.value.find((item) => item.id === panel.id)
      if (!doc) return
      documents.value = documents.value.filter((item) => item.id !== panel.id)
      if (doc.kind === 'plot' && sourceDocumentId.value === doc.id)
        sourceDocumentId.value = documents.value.find((item) => item.kind === 'plot')?.id ?? null
      scheduleSave()
    })
    event.api.onDidLayoutChange(() => {
      if (!restoringLayout) scheduleSave()
    })
  }
  function restoreInitialLayout() {
    const dock = api.value
    if (!dock || layoutRestored) return
    layoutRestored = true
    restoringLayout = true
    try {
      if (savedLayout.value)
        dock.fromJSON(savedLayout.value as unknown as Parameters<typeof dock.fromJSON>[0])
      else if (documents.value.length === 0) createPlot()
      else restorePanels()
      activateRestoredDocument()
    } catch (cause) {
      layoutRestored = false
      error.value = `Unable to restore Dockview layout: ${cause instanceof Error ? cause.message : String(cause)}`
      if (documents.value.length > 0) restorePanels()
    } finally {
      restoringLayout = false
    }
  }
  function activateRestoredDocument() {
    if (activeDocumentId.value) api.value?.getPanel(activeDocumentId.value)?.api.setActive()
    const active = documents.value.find((doc) => doc.id === activeDocumentId.value)
    sourceDocumentId.value =
      active?.kind === 'plot'
        ? active.id
        : (documents.value.find((doc) => doc.kind === 'plot')?.id ?? null)
  }
  function restorePanels() {
    const dock = api.value
    if (!dock) return
    for (const doc of documents.value)
      dock.addPanel({
        id: doc.id,
        component: 'StudioDocument',
        title: doc.title,
        params: { documentId: doc.id },
      })
  }
  function createPlot(view?: import('@/types').PlotView) {
    const id = crypto.randomUUID()
    const initialView = view ?? {
      version: 1 as const,
      runs: [],
      charts: [
        {
          id: crypto.randomUUID(),
          title: 'Chart 1',
          x: 0,
          y: 0,
          w: 12,
          h: 4,
          curveStyles: [],
          viewState: {},
          linked: true,
          xLabel: 'time (s)',
          yLabel: '',
          legend: true,
        },
      ],
      syncCharts: true,
      maxPoints: 1600,
      missing: 'warn' as const,
    }
    const doc: StudioDocument = {
      id,
      kind: 'plot',
      title: `Plot ${documents.value.filter((d) => d.kind === 'plot').length + 1}`,
      view: initialView,
      dirty: false,
    }
    documents.value = [...documents.value, doc]
    api.value?.addPanel({
      id,
      component: 'StudioDocument',
      title: doc.title,
      params: { documentId: id },
    })
    activeDocumentId.value = id
    sourceDocumentId.value = id
    scheduleSave()
    return id
  }
  function applyScriptResult(
    resourceId: string,
    view: PlotView | undefined,
    replaceConfirmed: boolean,
  ) {
    if (!view) return false
    const target = documents.value.find((doc) => doc.kind === 'plot' && doc.scriptId === resourceId)
    if (target?.kind === 'plot') {
      if (target.dirty && !replaceConfirmed) return false
      updateDocument({ ...target, view, dirty: false })
      return true
    }
    const id = createPlot(view)
    const created = documents.value.find((doc) => doc.id === id)
    if (created?.kind === 'plot') updateDocument({ ...created, scriptId: resourceId })
    return true
  }
  function openResource(resource: StudioResource) {
    if (resource.kind === 'data') {
      let plot = documents.value.find(
        (doc) => doc.kind === 'plot' && doc.id === activeDocumentId.value,
      )
      plot ??= documents.value.find((doc) => doc.kind === 'plot')
      const plotId = plot?.id ?? createPlot()
      sourceDocumentId.value = plotId
      selectedSourceDocumentId.value = plotId
      selectedSourceId.value = resource.id
      if (plotId !== activeDocumentId.value) api.value?.getPanel(plotId)?.api.setActive()
      return plotId
    }
    const existing = documents.value.find(
      (doc) => doc.kind !== 'plot' && doc.resourceId === resource.id,
    )
    if (existing) {
      api.value?.getPanel(existing.id)?.api.setActive()
      return existing.id
    }
    const doc: StudioDocument =
      resource.kind === 'model'
        ? {
            id: crypto.randomUUID(),
            title: resourceDisplayPath(
              roots.value.find((root) => root.id === resource.rootId),
              resource.relativePath,
            ),
            kind: 'model',
            resourceId: resource.id,
            pathStack: [],
          }
        : { id: crypto.randomUUID(), title: resource.name, kind: 'script', resourceId: resource.id }
    documents.value = [...documents.value, doc]
    api.value?.addPanel({
      id: doc.id,
      component: 'StudioDocument',
      title: doc.title,
      params: { documentId: doc.id },
    })
    activeDocumentId.value = doc.id
    scheduleSave()
    return doc.id
  }
  function locateModelPort(target: { resourceId: string; identity: string; portPath: string }) {
    const byIdentity = documents.value.find(
      (doc) => doc.kind === 'model' && doc.identity === target.identity,
    )
    if (byIdentity?.kind === 'model') {
      updateDocument({ ...byIdentity, selectedPortPath: target.portPath })
      api.value?.getPanel(byIdentity.id)?.api.setActive()
      activeDocumentId.value = byIdentity.id
      return byIdentity.id
    }

    const resource = resources.value.find(
      (item) => item.id === target.resourceId && item.kind === 'model',
    )
    if (!resource) return null
    const sameResource = documents.value.find(
      (doc) => doc.kind === 'model' && doc.resourceId === target.resourceId,
    )
    if (sameResource?.kind === 'model' && !sameResource.identity) {
      updateDocument({
        ...sameResource,
        identity: target.identity,
        selectedPortPath: target.portPath,
      })
      api.value?.getPanel(sameResource.id)?.api.setActive()
      activeDocumentId.value = sameResource.id
      return sameResource.id
    }

    const doc: StudioDocument = {
      id: crypto.randomUUID(),
      title: resourceDisplayPath(
        roots.value.find((root) => root.id === resource.rootId),
        resource.relativePath,
      ),
      kind: 'model',
      resourceId: resource.id,
      identity: target.identity,
      pathStack: [],
      selectedPortPath: target.portPath,
    }
    documents.value = [...documents.value, doc]
    api.value?.addPanel({
      id: doc.id,
      component: 'StudioDocument',
      title: doc.title,
      params: { documentId: doc.id },
    })
    activeDocumentId.value = doc.id
    scheduleSave()
    return doc.id
  }
  function closeDocument(id: string) {
    api.value?.getPanel(id)?.api.close()
    documents.value = documents.value.filter((doc) => doc.id !== id)
    scheduleSave()
  }
  async function saveFile(path: string) {
    await request('/workspace/save-file', {
      method: 'POST',
      body: JSON.stringify({ path, workspace: snapshot() }),
    })
  }
  async function loadFile(path: string) {
    const loaded = await request<{ workspace: StudioWorkspace; warnings: string[] }>(
      '/workspace/load-file',
      { method: 'POST', body: JSON.stringify({ path }) },
    )
    const restored = await request<ResourceCatalog>('/resources')
    const ids = new Set(loaded.workspace.documents.map((doc) => doc.id))
    if (
      ids.size !== loaded.workspace.documents.length ||
      (loaded.workspace.activeDocumentId && !ids.has(loaded.workspace.activeDocumentId))
    )
      throw new Error('Workspace file has invalid document identities.')
    const dock = api.value
    const previous = {
      roots: roots.value,
      resources: resources.value,
      documents: documents.value,
      activeDocumentId: activeDocumentId.value,
      layout: dock?.toJSON() ?? null,
    }
    restoringLayout = true
    try {
      roots.value = loaded.workspace.roots
      resources.value = restored.resources
      documents.value = loaded.workspace.documents
      activeDocumentId.value = loaded.workspace.activeDocumentId
      const active = documents.value.find((doc) => doc.id === activeDocumentId.value)
      sourceDocumentId.value =
        active?.kind === 'plot'
          ? active.id
          : (documents.value.find((doc) => doc.kind === 'plot')?.id ?? null)
      savedLayout.value = loaded.workspace.layout
      if (dock) {
        if (loaded.workspace.layout)
          dock.fromJSON(
            loaded.workspace.layout as unknown as Parameters<DockviewApi['fromJSON']>[0],
          )
        else {
          dock.clear()
          restorePanels()
        }
        activateRestoredDocument()
        layoutRestored = true
      } else layoutRestored = false
    } catch (cause) {
      roots.value = previous.roots
      resources.value = previous.resources
      documents.value = previous.documents
      activeDocumentId.value = previous.activeDocumentId
      savedLayout.value = previous.layout as unknown as Record<string, unknown> | null
      layoutRestored = false
      if (dock && previous.layout) {
        try {
          dock.fromJSON(previous.layout)
        } catch (rollbackCause) {
          error.value = `Workspace restore failed and the previous layout could not be reloaded: ${rollbackCause instanceof Error ? rollbackCause.message : String(rollbackCause)}`
        }
      }
      throw new Error(
        `Unable to load workspace file: ${cause instanceof Error ? cause.message : String(cause)}`,
        { cause },
      )
    } finally {
      restoringLayout = false
    }
    scheduleSave()
  }
  async function importLegacyPlot(view: PlotView, rootId: string) {
    const result = await request<PlotResult>('/workspace/import-plot', {
      method: 'POST',
      body: JSON.stringify({ view, rootId }),
    })
    return createPlot(result.view)
  }
  function dispose() {
    eventSource?.close()
    clearTimeout(persistTimer)
  }
  function markScriptDirty(resourceId: string, dirty: boolean) {
    const next = new Set(dirtyScriptIds.value)
    if (dirty) next.add(resourceId)
    else next.delete(resourceId)
    dirtyScriptIds.value = next
  }
  function clearScriptChanged(resourceId: string) {
    const next = new Set(changedScriptIds.value)
    next.delete(resourceId)
    changedScriptIds.value = next
  }
  function confirmClose(id: string) {
    const doc = documents.value.find((item) => item.id === id)
    const scriptDirty =
      doc?.kind === 'script' &&
      [doc.resourceId, ...scriptResourcesOwnedBy(id)].some((resourceId) =>
        dirtyScriptIds.value.has(resourceId),
      )
    return (
      !((doc?.kind === 'plot' && doc.dirty) || scriptDirty) ||
      window.confirm(translate('studio.closeUnsaved'))
    )
  }
  function isScriptDirty(resourceId: string) {
    return dirtyScriptIds.value.has(resourceId)
  }
  function discardScriptDrafts(documentId: string) {
    for (const resourceId of discardScriptDocumentModels(documentId))
      markScriptDirty(resourceId, false)
  }
  return {
    roots,
    resources,
    documents,
    activeDocumentId,
    sourceDocumentId,
    selectedSourceId,
    selectedSourceDocumentId,
    changedScriptIds,
    changedSourceIds,
    catalogRevision,
    listing,
    busy,
    initialized,
    error,
    dirtyDocuments,
    initialize,
    browse,
    refreshResources,
    addRoots,
    relocateRoot,
    removeRoot,
    setDockview,
    createPlot,
    applyScriptResult,
    openResource,
    locateModelPort,
    closeDocument,
    updateDocument,
    markScriptDirty,
    clearScriptChanged,
    isScriptDirty,
    confirmClose,
    discardScriptDrafts,
    saveFile,
    loadFile,
    importLegacyPlot,
    dispose,
  }
})
