/**
 * 端口解析回归：只允许精确关联参与端口展示与模型导航。
 */
import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { useArtifactStore } from '@/stores/artifactStore'
import type { ArtifactPort, ArtifactPortsResponse, ArtifactResolution } from '@/types'

/** 一个系统输出端口，供端口查询断言使用。 */
const positionPort: ArtifactPort = {
  name: 'position',
  path: 'Root::position',
  kind: 'system_output',
  dim: [1],
  dtype: 'Float',
  description: 'Position',
  unit: 'm',
}

/** 精确命中的列匹配表。 */
const exactMatch: ArtifactPortsResponse = {
  ports: [positionPort],
  columns: {
    'y:position': { portPath: 'Root::position', component: 'Root', confidence: 'exact' },
  },
}

const resolveArtifact = vi.fn<(sourceId: string) => Promise<ArtifactResolution>>()
const getArtifactPorts = vi.fn<(sourceId: string) => Promise<ArtifactPortsResponse>>()

vi.mock('@/api/client', async (importOriginal) => {
  const actual = await importOriginal<typeof import('@/api/client')>()
  return {
    ...actual,
    resolveArtifact: (sourceId: string) => resolveArtifact(sourceId),
    getArtifactPorts: (sourceId: string) => getArtifactPorts(sourceId),
  }
})

describe('artifact store', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    resolveArtifact.mockReset()
    getArtifactPorts.mockReset()
  })

  it('starts idle and resolves the exact status with ports', async () => {
    resolveArtifact.mockResolvedValue({ status: 'exact', root: '/tmp/artifacts', warnings: [] })
    getArtifactPorts.mockResolvedValue(exactMatch)

    const store = useArtifactStore()
    expect(store.statusFor('a.parquet')).toBe('idle')

    await store.ensure('a.parquet')

    expect(store.statusFor('a.parquet')).toBe('exact')
    expect(store.confidenceFor('a.parquet', 'y:position')).toBe('exact')
    expect(store.portPathFor('a.parquet', 'y:position')).toBe('Root::position')
    expect(store.portFor('a.parquet', 'y:position')?.unit).toBe('m')
    expect(store.confidenceFor('a.parquet', 'x:x')).toBe('unlinked')
  })

  it('skips the port query when the recording is unlinked', async () => {
    resolveArtifact.mockResolvedValue({ status: 'unlinked', warnings: ['no artifact root'] })

    const store = useArtifactStore()
    await store.ensure('a.parquet')

    expect(getArtifactPorts).not.toHaveBeenCalled()
    expect(store.statusFor('a.parquet')).toBe('unlinked')
    expect(store.warningsFor('a.parquet')).toEqual(['no artifact root'])
    expect(store.portsOf('a.parquet')).toEqual([])
  })

  it('caches the resolution until forced', async () => {
    resolveArtifact.mockResolvedValue({ status: 'exact', warnings: [] })
    getArtifactPorts.mockResolvedValue(exactMatch)

    const store = useArtifactStore()
    await store.ensure('a.parquet')
    await store.ensure('a.parquet')
    expect(resolveArtifact).toHaveBeenCalledTimes(1)

    await store.ensure('a.parquet', { force: true })
    expect(resolveArtifact).toHaveBeenCalledTimes(2)
  })

  it('reports a readable error and keeps the panel usable', async () => {
    resolveArtifact.mockRejectedValue(new Error('boom'))

    const store = useArtifactStore()
    await store.ensure('a.parquet')

    expect(store.statusFor('a.parquet')).toBe('error')
    expect(store.errorFor('a.parquet')).toBe('boom')
    expect(store.confidenceFor('a.parquet', 'y:position')).toBe('unlinked')
  })

  it('treats inferred matches as missing exact links', async () => {
    const store = useArtifactStore()
    resolveArtifact.mockResolvedValue({ status: 'exact', warnings: [] })
    getArtifactPorts.mockResolvedValue({
      ports: [positionPort],
      columns: {
        'y:position': { portPath: 'Root::position', component: 'Root', confidence: 'inferred' },
      },
    })
    await store.ensure('a.parquet')
    expect(store.confidenceFor('a.parquet', 'y:position')).toBe('unlinked')
    expect(store.portFor('a.parquet', 'y:position')).toBeUndefined()
  })
})

it('retries a failed port query without caching a partial resolution', async () => {
  setActivePinia(createPinia())
  resolveArtifact.mockReset()
  getArtifactPorts.mockReset()
  resolveArtifact.mockResolvedValue({ status: 'exact', warnings: [] })
  getArtifactPorts
    .mockRejectedValueOnce(new Error('ports unavailable'))
    .mockResolvedValueOnce(exactMatch)
  const store = useArtifactStore()
  await store.ensure('retry.parquet')
  expect(store.resolutions['retry.parquet']).toBeUndefined()
  await store.ensure('retry.parquet')
  expect(store.portFor('retry.parquet', 'y:position')?.unit).toBe('m')
})

it('does not restore old artifact responses after reset', async () => {
  setActivePinia(createPinia())
  resolveArtifact.mockReset()
  getArtifactPorts.mockReset()
  resolveArtifact.mockResolvedValue({ status: 'exact', warnings: [] })
  let deliver!: (value: typeof exactMatch) => void
  getArtifactPorts.mockImplementationOnce(
    () =>
      new Promise((resolve) => {
        deliver = resolve
      }),
  )
  const store = useArtifactStore()
  const old = store.ensure('old.parquet')
  await Promise.resolve()
  store.reset()
  deliver(exactMatch)
  await old
  expect(store.resolutions).toEqual({})
  expect(store.portsBySource).toEqual({})
  expect(store.pendingBySource).toEqual({})
})
