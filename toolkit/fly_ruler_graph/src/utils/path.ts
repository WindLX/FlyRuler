export function leafName(path: string): string {
  const owner = path.includes('::') ? path.slice(0, path.lastIndexOf('::')) : path
  return owner.split('.').at(-1) ?? owner
}

export function syntheticLeafName(path: string): string {
  return leafName(path).replace(/^_expr_(?:effect_)?/, '')
}

export function relativePortRef(ref: string, currentSystemPath: string): string {
  const separatorIndex = ref.lastIndexOf('::')
  if (separatorIndex < 0) return ref

  const owner = ref.slice(0, separatorIndex)
  const port = ref.slice(separatorIndex + 2)
  if (owner === currentSystemPath) return `system::${port}`

  const childPrefix = `${currentSystemPath}.`
  if (owner.startsWith(childPrefix)) {
    return `${owner.slice(childPrefix.length)}::${port}`
  }

  return ref
}
