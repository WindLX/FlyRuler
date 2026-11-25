import type { EffectMetadata, SystemData } from '@/types'

export interface EffectRow {
  path: string
  name: string
  owner: string
  group: string | null
  retained: boolean
  metadata?: EffectMetadata
}

/** 从同一份 IR 合并声明目录与保留的根；不把合成块路径当成诊断身份。 */
export function indexEffects(root: SystemData) {
  const scopes = new Map<SystemData, string>()
  const blockEffects = new Map<string, Set<string>>()
  const retained = new Map<string, EffectMetadata | undefined>()

  function visit(system: SystemData, owner: string) {
    scopes.set(system, owner)
    for (const [path, block] of Object.entries(system.blocks)) {
      const paths = new Set<string>()
      for (const name of Object.keys(block.effects)) {
        const publicPath = block.effect_output_paths?.[name] ?? `${path}::${name}`
        paths.add(publicPath)
        retained.set(publicPath, block.effect_metadata?.[name])
      }
      if (paths.size) blockEffects.set(path, paths)
    }
    for (const child of system.subsystems) visit(child, `${owner}.${child.name}`)
  }
  visit(root, 'Root')

  const catalog = root.effect_catalog
  const paths = catalog === undefined ? [...retained.keys()] : Object.keys(catalog)
  const rows: EffectRow[] = paths.sort().map((path) => {
    const sep = path.lastIndexOf('::')
    return {
      path,
      owner: path.slice(0, sep),
      name: path.slice(sep + 2),
      group: catalog?.[path] ?? null,
      retained: retained.has(path),
      metadata: retained.get(path),
    }
  })
  return { rows, scopes, blockEffects }
}
