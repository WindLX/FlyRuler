import type { ResourceRoot } from '@/types/studio'

function basename(path: string) {
  const parts = path
    .replace(/[\\/]+$/, '')
    .split(/[\\/]/)
    .filter(Boolean)
  return parts[parts.length - 1] ?? ''
}

/** File roots are labeled by their parent directory; directory roots by their own name. */
export function resourceRootDisplayName(root: ResourceRoot | undefined): string {
  if (!root) return ''
  const normalized = root.path.replace(/[\\/]+$/, '')
  if (root.kind === 'directory') return basename(normalized) || root.path
  const parent = normalized.replace(/[\\/][^\\/]*$/, '') || (normalized.startsWith('/') ? '/' : '')
  return basename(parent) || parent || root.path
}

export function resourceDisplayPath(root: ResourceRoot | undefined, relativePath: string) {
  const label = resourceRootDisplayName(root)
  return label ? `${label} / ${relativePath}` : relativePath
}
