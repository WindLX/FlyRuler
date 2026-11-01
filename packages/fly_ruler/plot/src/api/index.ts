import type { Description, Presentation, Range } from '@/types'
export async function checked(response: Response): Promise<Response> {
  if (!response.ok) {
    const error = await response.json()
    throw new Error(error.detail)
  }
  return response
}
export async function description(): Promise<Description> {
  return (await checked(await fetch('/api/view'))).json()
}
export function decode(buffer: ArrayBuffer): [number, number][] {
  if (buffer.byteLength % 16 !== 0) throw new Error('Invalid XY binary length')
  const view = new DataView(buffer)
  const result: [number, number][] = []
  for (let offset = 0; offset < buffer.byteLength; offset += 16)
    result.push([view.getFloat64(offset, true), view.getFloat64(offset + 8, true)])
  return result
}
export async function series(
  id: string,
  width: number,
  range: Range,
  signal: AbortSignal,
): Promise<[number, number][]> {
  const params = new URLSearchParams({
    id,
    width: String(Math.max(1, Math.min(8192, Math.ceil(width)))),
  })
  if (range) {
    params.set('xmin', String(range[0]))
    params.set('xmax', String(range[1]))
  }
  return decode(
    await (await checked(await fetch(`/api/series?${params}`, { signal }))).arrayBuffer(),
  )
}
export async function exportPython(value: Presentation): Promise<Blob> {
  return (
    await checked(
      await fetch('/api/presentation/python', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(value),
      }),
    )
  ).blob()
}
