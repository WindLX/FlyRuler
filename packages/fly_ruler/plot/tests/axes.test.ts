import { describe, expect, it } from 'vitest'
import { dataBounds, viewRange } from '../src/axes'
const mixed = { points: 6, xmin: -2, xmax: 1000, positive_xmin: 0.1, positive_xmax: 100 }
const positive = { points: 3, xmin: 1, xmax: 100, positive_xmin: 1, positive_xmax: 100 }
const empty = { points: 0, xmin: null, xmax: null, positive_xmin: null, positive_xmax: null }
const log = { curves: ['a'], x_scale: 'log' as const, x_min: null, x_max: null }

describe('horizontal logarithmic domains', () => {
  it('uses full positive sample bounds instead of the mixed raw extent', () => {
    expect(dataBounds(log, { a: mixed })).toEqual([0.1, 100])
    expect(viewRange(log, { a: mixed }, null)).toEqual([0.1, 100])
  })
  it('keeps positive-only domains and explicit expanded ranges', () => {
    expect(viewRange(log, { a: positive }, null)).toEqual([1, 100])
    expect(viewRange({ ...log, x_min: 0.01, x_max: 200 }, { a: positive }, null)).toEqual([
      0.01, 200,
    ])
  })
  it('normalizes linked linear windows without passing zero to logarithmic zoom', () => {
    expect(viewRange(log, { a: mixed }, [-5, 25])).toEqual([0.1, 25])
    expect(viewRange(log, { a: mixed }, [-5, -1])).toBeNull()
  })
  it('reports no positive domain instead of inventing a range', () => {
    expect(dataBounds(log, { a: empty })).toBeNull()
    expect(viewRange(log, { a: empty }, null)).toBeNull()
  })
  it('preserves linear automatic ranges and limits', () => {
    const linear = { ...log, x_scale: 'linear' as const }
    expect(dataBounds(linear, { a: mixed })).toEqual([-2, 1000])
    expect(viewRange(linear, { a: mixed }, null)).toBeNull()
    expect(viewRange({ ...linear, x_min: -5, x_max: 2000 }, { a: mixed }, null)).toEqual([-5, 2000])
  })
})
