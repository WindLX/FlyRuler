import { createPinia, setActivePinia } from 'pinia'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { PlotView } from '@/types'
import { useStudioStore } from './studioStore'
import { acquireScriptModel, scriptResourcesOwnedBy } from '@/composables/scriptModelDrafts'

function view(title: string): PlotView {
  return {
    version: 1,
    runs: [],
    charts: [
      {
        id: 'chart',
        title,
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
    missing: 'warn',
  }
}

describe('script output documents', () => {
  beforeEach(() => {
    vi.useFakeTimers()
    setActivePinia(createPinia())
  })
  afterEach(() => {
    vi.clearAllTimers()
    vi.useRealTimers()
  })

  it('keeps failed runs from changing or creating output pages', () => {
    const studio = useStudioStore()
    const original = view('GUI page')
    const id = studio.createPlot(original)
    const plot = studio.documents.find((doc) => doc.id === id)
    if (plot?.kind !== 'plot') throw new Error('created plot document is missing')
    studio.updateDocument({ ...plot, scriptId: 'script-resource' })

    expect(studio.applyScriptResult('script-resource', undefined, true)).toBe(false)
    expect(studio.documents).toHaveLength(1)
    expect(studio.documents.find((doc) => doc.id === id)).toMatchObject({
      view: original,
      dirty: false,
    })
  })

  it('requires confirmation before replacing GUI edits and replaces the script resource page on success', () => {
    const studio = useStudioStore()
    const id = studio.createPlot(view('GUI page'))
    const plot = studio.documents.find((doc) => doc.id === id)
    if (plot?.kind !== 'plot') throw new Error('created plot document is missing')
    studio.updateDocument({ ...plot, scriptId: 'script-resource', dirty: true })

    expect(studio.applyScriptResult('script-resource', view('new output'), false)).toBe(false)
    expect(studio.documents.find((doc) => doc.id === id)).toMatchObject({
      view: view('GUI page'),
      dirty: true,
    })
    expect(studio.applyScriptResult('script-resource', view('new output'), true)).toBe(true)
    expect(studio.documents).toHaveLength(1)
    expect(studio.documents.find((doc) => doc.id === id)).toMatchObject({
      view: view('new output'),
      dirty: false,
      scriptId: 'script-resource',
    })
  })

  it('creates independent output pages keyed by script resource id', () => {
    const studio = useStudioStore()
    studio.applyScriptResult('script-a', view('A'), true)
    studio.applyScriptResult('script-b', view('B'), true)

    expect(
      studio.documents.filter((doc) => doc.kind === 'plot').map((doc) => doc.scriptId),
    ).toEqual(['script-a', 'script-b'])
    studio.applyScriptResult('script-a', view('A rerun'), true)
    expect(studio.documents).toHaveLength(2)
    expect(
      studio.documents.find((doc) => doc.kind === 'plot' && doc.scriptId === 'script-a'),
    ).toMatchObject({ view: view('A rerun') })
  })

  it('checks dirty helper models owned by this script tab but ignores unrelated sibling scripts', () => {
    const studio = useStudioStore()
    studio.documents.push({
      id: 'entry-doc',
      title: 'entry',
      kind: 'script',
      resourceId: 'entry-resource',
    })
    const entry = {
      value: 'entry disk',
      getValue() {
        return this.value
      },
      setValue(value: string) {
        this.value = value
      },
    }
    const helper = {
      value: 'helper disk',
      getValue() {
        return this.value
      },
      setValue(value: string) {
        this.value = value
      },
    }
    acquireScriptModel('entry-resource', 'entry-doc', entry, entry.value)
    acquireScriptModel('helper-resource', 'entry-doc', helper, helper.value)
    studio.markScriptDirty('helper-resource', true)
    const original = Object.getOwnPropertyDescriptor(window, 'confirm')
    const confirm = vi.fn(() => false)
    Object.defineProperty(window, 'confirm', { configurable: true, value: confirm })
    try {
      expect(studio.confirmClose('entry-doc')).toBe(false)
      expect(confirm).toHaveBeenCalledOnce()
      studio.markScriptDirty('helper-resource', false)
      studio.markScriptDirty('sibling-script-resource', true)
      expect(studio.confirmClose('entry-doc')).toBe(true)
      expect(confirm).toHaveBeenCalledOnce()
    } finally {
      if (original) Object.defineProperty(window, 'confirm', original)
      else Reflect.deleteProperty(window, 'confirm')
      studio.discardScriptDrafts('entry-doc')
    }
  })

  it('does not claim unvisited sibling script models as document-owned drafts', () => {
    const entry = {
      value: 'entry',
      getValue() {
        return this.value
      },
      setValue(value: string) {
        this.value = value
      },
    }
    acquireScriptModel('entry-only-resource', 'entry-only-doc', entry, entry.value)

    expect(scriptResourcesOwnedBy('entry-only-doc')).toEqual(['entry-only-resource'])
    expect(scriptResourcesOwnedBy('entry-only-doc')).not.toContain('unvisited-sibling-resource')
  })
})

describe('model port navigation', () => {
  beforeEach(() => {
    vi.useFakeTimers()
    setActivePinia(createPinia())
  })
  afterEach(() => {
    vi.clearAllTimers()
    vi.useRealTimers()
  })

  it('reuses an open model document with the same verified identity across manifests', () => {
    const studio = useStudioStore()
    studio.roots = [{ id: 'root', path: '/models', kind: 'directory' }]
    studio.resources = [
      {
        id: 'manifest-b',
        rootId: 'root',
        path: '/models/b/manifest.json',
        relativePath: 'b/manifest.json',
        name: 'manifest.json',
        kind: 'model',
        missing: false,
      },
    ]
    studio.documents.push({
      id: 'model-a-doc',
      title: 'a/manifest.json',
      kind: 'model',
      resourceId: 'manifest-a',
      identity: 'system-identity',
      pathStack: [],
    })

    const result = studio.locateModelPort({
      resourceId: 'manifest-b',
      identity: 'system-identity',
      portPath: 'Root::position',
    })

    expect(result).toBe('model-a-doc')
    expect(studio.documents).toHaveLength(1)
    expect(studio.documents[0]).toMatchObject({
      resourceId: 'manifest-a',
      identity: 'system-identity',
      selectedPortPath: 'Root::position',
    })
  })

  it('opens a separate document when the verified system identity differs at the same port path', () => {
    const studio = useStudioStore()
    studio.roots = [{ id: 'root', path: '/models', kind: 'directory' }]
    studio.resources = [
      {
        id: 'manifest-b',
        rootId: 'root',
        path: '/models/b/manifest.json',
        relativePath: 'b/manifest.json',
        name: 'manifest.json',
        kind: 'model',
        missing: false,
      },
    ]
    studio.documents.push({
      id: 'model-a-doc',
      title: 'a/manifest.json',
      kind: 'model',
      resourceId: 'manifest-a',
      identity: 'identity-a',
      pathStack: [],
      selectedPortPath: 'Root::position',
    })

    const result = studio.locateModelPort({
      resourceId: 'manifest-b',
      identity: 'identity-b',
      portPath: 'Root::position',
    })

    expect(result).not.toBe('model-a-doc')
    expect(studio.documents).toHaveLength(2)
    expect(studio.documents.find((doc) => doc.id === 'model-a-doc')).toMatchObject({
      resourceId: 'manifest-a',
      identity: 'identity-a',
      selectedPortPath: 'Root::position',
    })
    expect(studio.documents.find((doc) => doc.id === result)).toMatchObject({
      resourceId: 'manifest-b',
      identity: 'identity-b',
      selectedPortPath: 'Root::position',
    })
  })
})
