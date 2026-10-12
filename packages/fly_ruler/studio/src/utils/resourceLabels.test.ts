import { describe, expect, it } from 'vitest'
import type { ResourceRoot } from '@/types/studio'
import { resourceDisplayPath, resourceRootDisplayName } from './resourceLabels'

describe('resource labels', () => {
  it('uses the parent directory for file roots and the root basename for directory roots', () => {
    const fileRoot: ResourceRoot = {
      id: 'single-file',
      path: '/srv/run-a/run.parquet',
      kind: 'file',
    }
    const directoryRoot: ResourceRoot = { id: 'directory', path: '/srv/run-a', kind: 'directory' }
    expect(resourceRootDisplayName(fileRoot)).toBe('run-a')
    expect(resourceRootDisplayName(directoryRoot)).toBe('run-a')
    expect(resourceDisplayPath(fileRoot, 'run.parquet')).toBe('run-a / run.parquet')
  })

  it('distinguishes same-name file roots by their containing directory', () => {
    const first: ResourceRoot = { id: 'first', path: '/srv/flight-a/run.parquet', kind: 'file' }
    const second: ResourceRoot = { id: 'second', path: '/srv/flight-b/run.parquet', kind: 'file' }
    expect(resourceDisplayPath(first, 'run.parquet')).toBe('flight-a / run.parquet')
    expect(resourceDisplayPath(second, 'run.parquet')).toBe('flight-b / run.parquet')
  })
})
