import { beforeEach, expect, it, vi } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'
import { useScriptStore } from './scriptStore'
import { getScriptFiles, readScriptFile, runScript, saveScriptFile } from '@/api/client'
const apply = vi.hoisted(() => vi.fn())
vi.mock('@/composables/usePlotView', () => ({ usePlotView: () => ({ applyView: apply }) }))
vi.mock('@/api/client', () => ({
  getScriptFiles: vi.fn(async () => ({ entry: 'main.ts', files: ['main.ts', 'helper.ts'] })),
  getStartupScript: vi.fn(async () => ({})),
  readScriptFile: vi.fn(async (id: string) => ({
    id,
    content: 'original',
    revision: 'r1',
    readonly: false,
  })),
  saveScriptFile: vi.fn(async (id: string, content: string) => ({
    id,
    content,
    revision: 'r3',
    readonly: false,
  })),
  runScript: vi.fn(async () => ({ stderr: 'Type error', exitCode: 1 })),
}))
beforeEach(() => {
  setActivePinia(createPinia())
  vi.clearAllMocks()
})
it('preserves drafts across panel closure and external changes, then reloads explicitly', async () => {
  const store = useScriptStore()
  await store.initialize()
  store.documents['main.ts']!.draft = 'web edits'
  store.open = false
  vi.mocked(readScriptFile).mockResolvedValueOnce({
    id: 'main.ts',
    content: 'external',
    revision: 'r2',
    readonly: false,
  })
  await store.refresh()
  expect(store.documents['main.ts']!.draft).toBe('web edits')
  expect(store.documents['main.ts']!.external?.content).toBe('external')
  store.reload('main.ts')
  expect(store.documents['main.ts']!.draft).toBe('external')
})
it('does not apply failed runs and saves all dirty modules before running', async () => {
  const store = useScriptStore()
  await store.initialize()
  store.documents['main.ts']!.draft = 'main edits'
  store.documents['helper.ts']!.draft = 'helper edits'
  await store.run(true)
  expect(saveScriptFile).toHaveBeenCalledTimes(2)
  expect(runScript).toHaveBeenCalledTimes(1)
  expect(apply).not.toHaveBeenCalled()
  expect(store.error).toBe('Type error')
  store.documents['helper.ts']!.draft = 'more edits'
  vi.mocked(saveScriptFile).mockRejectedValueOnce(new Error('Conflict'))
  await store.run(true)
  expect(runScript).toHaveBeenCalledTimes(1)
})

it('serializes a stale refresh with a concurrent save', async () => {
  const store = useScriptStore()
  await store.initialize()
  let release!: (file: Awaited<ReturnType<typeof readScriptFile>>) => void
  let signal!: () => void
  const reading = new Promise<void>((resolve) => {
    signal = resolve
  })
  vi.mocked(readScriptFile)
    .mockImplementationOnce(async (id) => ({
      id,
      content: 'original',
      revision: 'r1',
      readonly: false,
    }))
    .mockImplementationOnce(
      () =>
        new Promise((resolve) => {
          release = resolve
          signal()
        }),
    )
  const refresh = store.refresh()
  await reading
  store.documents['main.ts']!.draft = 'saved text'
  const save = store.save('main.ts')
  release({ id: 'helper.ts', content: 'original', revision: 'r1', readonly: false })
  await Promise.all([refresh, save])
  expect(store.documents['main.ts']!.content).toBe('saved text')
  expect(store.documents['main.ts']!.revision).toBe('r3')
})

it('marks added and deleted modules changed and allows discarding a deleted draft', async () => {
  const store = useScriptStore()
  await store.initialize()
  store.documents['helper.ts']!.draft = 'preserve me'
  vi.mocked(getScriptFiles).mockResolvedValueOnce({
    entry: 'main.ts',
    files: ['main.ts', 'new.ts'],
  })
  await store.refresh()
  expect(store.changed).toBe(true)
  expect(store.documents['helper.ts']!.draft).toBe('preserve me')
  expect(store.documents['helper.ts']!.deleted).toBe(true)
  store.discardDeleted('helper.ts')
  expect(store.documents['helper.ts']).toBeUndefined()
  expect(store.documents['new.ts']).toBeDefined()
})
