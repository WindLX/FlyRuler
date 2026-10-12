export interface ScriptResourceSource {
  id: string
  rootId: string
  relativePath: string
  content: string
}

export type TypeScriptPreprocessor = typeof import('typescript')

function resolveRelativePath(from: string, specifier: string): string | null {
  if (!specifier.startsWith('./') && !specifier.startsWith('../')) return null
  const parts = from.replaceAll('\\', '/').split('/').slice(0, -1)
  for (const part of specifier.split(/[\\/]/)) {
    if (!part || part === '.') continue
    if (part === '..') parts.pop()
    else parts.push(part)
  }
  return parts.join('/')
}

/** Return the entry's local TypeScript import closure, excluding sibling scripts it does not use. */
export function scriptDependencyResourceIds(
  typescript: TypeScriptPreprocessor,
  entryId: string,
  files: readonly ScriptResourceSource[],
): string[] {
  const byId = new Map(files.map((file) => [file.id, file]))
  const byLocation = new Map(
    files.map((file) => [`${file.rootId}/${file.relativePath.replaceAll('\\', '/')}`, file.id]),
  )
  const entry = byId.get(entryId)
  if (!entry) return []
  const visited = new Set<string>()
  const visit = (file: ScriptResourceSource) => {
    if (visited.has(file.id)) return
    visited.add(file.id)
    for (const imported of typescript.preProcessFile(file.content, true, true).importedFiles) {
      const specifier = imported.fileName
      const relativePath = resolveRelativePath(file.relativePath, specifier)
      if (!relativePath) continue
      const dependencyId = byLocation.get(`${file.rootId}/${relativePath}`)
      const dependency = dependencyId ? byId.get(dependencyId) : undefined
      if (dependency) visit(dependency)
    }
  }
  visit(entry)
  return [...visited]
}

export function dirtyScriptResources(
  resourceIds: readonly string[],
  isDirty: (resourceId: string) => boolean,
) {
  return resourceIds.filter(isDirty)
}
