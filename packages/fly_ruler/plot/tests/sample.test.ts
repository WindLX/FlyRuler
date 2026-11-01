import { afterEach, describe, expect, it, vi } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'
import { useView } from '../src/stores/view'

function pending() {
  let resolve!: (response: Response) => void
  const promise = new Promise<Response>((complete) => {
    resolve = complete
  })
  return { promise, resolve }
}
function setup() {
  setActivePinia(createPinia())
  const store = useView()
  store.selectedCurve = 'a'
  return store
}
afterEach(() => vi.unstubAllGlobals())

describe('original sample identity and response ordering', () => {
  it('binds the sample to its curve and clears it on selection change', async () => {
    const store = setup()
    vi.stubGlobal(
      'fetch',
      vi.fn(async () => Response.json({ index: 1, x: 2, y: 3 })),
    )
    await store.sample('a', 2, 3)
    expect(store.exact).toEqual({ curve: 'a', index: 1, x: 2, y: 3 })
    store.selectedCurve = 'b'
    expect(store.exact).toBeNull()
  })
  it('ignores a response after switching away and back', async () => {
    const store = setup(),
      old = pending()
    vi.stubGlobal(
      'fetch',
      vi.fn(() => old.promise),
    )
    const request = store.sample('a', 2, 3)
    store.selectedCurve = 'b'
    store.selectedCurve = 'a'
    old.resolve(Response.json({ index: 1, x: 2, y: 3 }))
    await request
    expect(store.exact).toBeNull()
  })
  it('keeps the latest probe when responses arrive in reverse order', async () => {
    const store = setup(),
      old = pending(),
      latest = pending()
    vi.stubGlobal(
      'fetch',
      vi.fn().mockReturnValueOnce(old.promise).mockReturnValueOnce(latest.promise),
    )
    const first = store.sample('a', 1, 1),
      second = store.sample('a', 2, 2)
    latest.resolve(Response.json({ index: 2, x: 2, y: 2 }))
    await second
    old.resolve(Response.json({ index: 1, x: 1, y: 1 }))
    await first
    expect(store.exact).toEqual({ curve: 'a', index: 2, x: 2, y: 2 })
  })
  it('does not surface an obsolete query error on the newly selected curve', async () => {
    const store = setup(),
      old = pending()
    vi.stubGlobal(
      'fetch',
      vi.fn(() => old.promise),
    )
    const request = store.sample('a', 1, 1)
    store.selectedCurve = 'b'
    old.resolve(Response.json({ detail: 'old failure' }, { status: 400 }))
    await request
    expect(store.error).toBe('')
  })
})
