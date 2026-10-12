import { describe, expect, it } from 'vitest'
import {
  acquireScriptModel,
  confirmAndCloseScriptDocument,
  discardScriptDocumentModels,
  saveScriptModel,
  scriptModelOwners,
} from './scriptModelDrafts'

class TextModel {
  private value: string
  constructor(value: string) {
    this.value = value
  }
  getValue() {
    return this.value
  }
  setValue(value: string) {
    this.value = value
  }
}

describe('shared script model drafts', () => {
  it('discards on the last confirmed owner and preserves models shared by another script document', () => {
    const model = new TextModel('disk version')
    acquireScriptModel('shared-helper-resource', 'script-doc-a', model, 'disk version')
    model.setValue('unsaved helper draft')
    acquireScriptModel('shared-helper-resource', 'script-doc-b', model, 'disk version')

    expect(discardScriptDocumentModels('script-doc-a')).toEqual([])
    expect(model.getValue()).toBe('unsaved helper draft')
    expect(scriptModelOwners('shared-helper-resource')).toEqual(['script-doc-b'])

    expect(discardScriptDocumentModels('script-doc-b')).toEqual(['shared-helper-resource'])
    expect(model.getValue()).toBe('disk version')
    expect(scriptModelOwners('shared-helper-resource')).toEqual([])
  })

  it('refreshes an unowned model from disk on reopen and tracks a successful save as the discard baseline', () => {
    const model = new TextModel('first disk version')
    acquireScriptModel('reopened-script-resource', 'first-doc', model, 'first disk version')
    model.setValue('saved draft')
    saveScriptModel('reopened-script-resource', 'saved draft')
    expect(discardScriptDocumentModels('first-doc')).toEqual(['reopened-script-resource'])
    expect(model.getValue()).toBe('saved draft')

    model.setValue('stale in-memory value')
    acquireScriptModel('reopened-script-resource', 'second-doc', model, 'external disk update')
    expect(model.getValue()).toBe('external disk update')
  })

  it('does not discard when close confirmation is cancelled', () => {
    const model = new TextModel('disk content')
    acquireScriptModel('cancelled-close-resource', 'cancelled-close-doc', model, 'disk content')
    model.setValue('keep this draft')
    let closed = false

    expect(
      confirmAndCloseScriptDocument(
        () => false,
        () => {
          discardScriptDocumentModels('cancelled-close-doc')
        },
        () => {
          closed = true
        },
      ),
    ).toBe(false)
    expect(closed).toBe(false)
    expect(model.getValue()).toBe('keep this draft')
    expect(scriptModelOwners('cancelled-close-resource')).toEqual(['cancelled-close-doc'])

    expect(
      confirmAndCloseScriptDocument(
        () => true,
        () => {
          discardScriptDocumentModels('cancelled-close-doc')
        },
        () => {
          closed = true
        },
      ),
    ).toBe(true)
    expect(closed).toBe(true)
    expect(model.getValue()).toBe('disk content')
    expect(scriptModelOwners('cancelled-close-resource')).toEqual([])
  })
})
