export interface ScriptTextModel {
  getValue(): string
  setValue(value: string): void
}

interface RegisteredModel {
  model: ScriptTextModel
  persistedContent: string
  owners: Set<string>
}

const modelsByResource = new Map<string, RegisteredModel>()

/** Share Monaco's resource model while tracking which open script documents use it. */
export function acquireScriptModel(
  resourceId: string,
  documentId: string,
  model: ScriptTextModel,
  diskContent: string,
) {
  let registered = modelsByResource.get(resourceId)
  if (!registered) {
    registered = { model, persistedContent: diskContent, owners: new Set() }
    modelsByResource.set(resourceId, registered)
    if (model.getValue() !== diskContent) model.setValue(diskContent)
  } else {
    if (registered.model !== model)
      throw new Error(`A different editor model is already registered for resource ${resourceId}.`)
    if (registered.owners.size === 0) {
      registered.persistedContent = diskContent
      if (model.getValue() !== diskContent) model.setValue(diskContent)
    }
  }
  registered.owners.add(documentId)
}

export function saveScriptModel(resourceId: string, content: string) {
  const registered = modelsByResource.get(resourceId)
  if (registered) registered.persistedContent = content
}

/** Discard only models no other open script document still uses. */
export function discardScriptDocumentModels(documentId: string): string[] {
  const discarded: string[] = []
  for (const [resourceId, registered] of modelsByResource) {
    if (!registered.owners.delete(documentId) || registered.owners.size > 0) continue
    if (registered.model.getValue() !== registered.persistedContent) {
      registered.model.setValue(registered.persistedContent)
    }
    discarded.push(resourceId)
  }
  return discarded
}

export function scriptModelOwners(resourceId: string): readonly string[] {
  return [...(modelsByResource.get(resourceId)?.owners ?? [])]
}

export function scriptResourcesOwnedBy(documentId: string): string[] {
  return [...modelsByResource].flatMap(([resourceId, registered]) =>
    registered.owners.has(documentId) ? [resourceId] : [],
  )
}

export function confirmAndCloseScriptDocument(
  confirm: () => boolean,
  discard: () => void,
  close: () => void,
) {
  if (!confirm()) return false
  discard()
  close()
  return true
}
