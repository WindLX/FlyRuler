import { describe, expect, it } from 'vitest'
import * as typescript from 'typescript'
import {
  dirtyScriptResources,
  scriptDependencyResourceIds,
  type ScriptResourceSource,
} from './scriptDependencies'

const files: ScriptResourceSource[] = [
  {
    id: 'a',
    rootId: 'root',
    relativePath: 'a.ts',
    content: "import { value } from './shared.ts'\nexport { value }",
  },
  {
    id: 'shared',
    rootId: 'root',
    relativePath: 'shared.ts',
    content: "export * from './nested/helper.ts'",
  },
  {
    id: 'helper',
    rootId: 'root',
    relativePath: 'nested/helper.ts',
    content: 'export const answer = 42',
  },
  { id: 'b', rootId: 'root', relativePath: 'b.ts', content: 'export const unrelated = true' },
  {
    id: 'other-root',
    rootId: 'other',
    relativePath: 'shared.ts',
    content: 'export const isolated = true',
  },
]

describe('script dependency drafts', () => {
  it('includes only the entry and its local import closure', () => {
    expect(scriptDependencyResourceIds(typescript, 'a', files)).toEqual(['a', 'shared', 'helper'])
  })

  it('warns only for dirty resources in the run dependency closure', () => {
    const dependencies = scriptDependencyResourceIds(typescript, 'a', files)
    const dirty = new Set(['b', 'helper'])
    expect(dirtyScriptResources(dependencies, (id) => dirty.has(id))).toEqual(['helper'])
  })
})
