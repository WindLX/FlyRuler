import { test, expect } from '@playwright/test'

test('real binary curves, presentation editing, export and tab isolation', async ({
  page,
  context,
}) => {
  const errors: string[] = []
  page.on('pageerror', (error) => errors.push(error.message))
  const baselineData = page.waitForResponse(
    (response) =>
      response.url().includes('/api/series?') && response.url().includes('id=baseline.h'),
  )
  await page.goto('/')
  await expect(page.locator('.plot-panel')).toHaveCount(4)
  await expect(page.locator('canvas').first()).toBeVisible()
  await page.getByTestId('curve-baseline.h').click()
  await baselineData
  await page.evaluate(
    () =>
      new Promise<void>((resolve) =>
        requestAnimationFrame(() => requestAnimationFrame(() => resolve())),
      ),
  )
  const box = await page.locator('canvas').first().boundingBox()
  expect(box).not.toBeNull()
  const originalSample = page.waitForResponse((response) => response.url().includes('exact=1'))
  await page.mouse.click(
    box!.x + 65 + (box!.width - 130) * 0.2,
    box!.y + 56 + (box!.height - 121) * Math.exp(-4 / 3),
  )
  const point = await (await originalSample).json()
  expect(point.x).toBeCloseTo(4, 1)
  expect(point.index).toBeGreaterThan(1900)
  const chart = page.locator('canvas').first()
  await chart.hover()
  const zoomRequest = page.waitForRequest(
    (request) => request.url().includes('/api/series?') && request.url().includes('xmin='),
  )
  await page.mouse.wheel(0, -300)
  const zoomed = await zoomRequest
  expect(new URL(zoomed.url()).searchParams.get('xmin')).not.toBeNull()
  await page.getByTestId('curve-baseline.h').click()
  await page.getByTestId('curve-label').fill('Edited baseline')
  await page.getByTestId('curve-color').fill('#ff0000')
  await page.getByTestId('panel-title').fill('Edited response')
  await expect(page.locator('.plot-panel h2').first()).toHaveText('Edited response')
  const second = await context.newPage()
  await second.goto('/')
  await expect(second.locator('.plot-panel h2').first()).not.toHaveText('Edited response')
  await page.getByTestId('move-curve').selectOption('speed')
  await expect(page.locator('.outline-panel').nth(1).getByTestId('curve-baseline.h')).toBeVisible()
  const [download] = await Promise.all([
    page.waitForEvent('download'),
    page.getByRole('button', { name: '导出 Python' }).click(),
  ])
  const path = await download.path()
  expect(path).not.toBeNull()
  const { readFile } = await import('node:fs/promises')
  const code = await readFile(path!, 'utf8')
  expect(code).toContain('plot.Presentation')
  expect(code).toContain('#ff0000')
  expect(code).toContain('Edited baseline')
  await page.screenshot({ path: 'test-results/plot-runtime.png', fullPage: true })
  expect(errors).toEqual([])
})

test('duplicate legend labels and extended axis limits survive Python export', async ({ page }) => {
  await page.goto('/')
  const first = page.locator('.plot-panel').first()
  await expect(first.locator('canvas')).toBeVisible()
  for (const id of ['baseline.h', 'candidate.h']) {
    await page.getByTestId(`curve-${id}`).click()
    await page.getByTestId('curve-label').fill('Same')
  }
  // Both legend items have the same display text but retain separate identities.
  const canvas = first.locator('canvas')
  const box = await canvas.boundingBox()
  expect(box).not.toBeNull()
  await page.mouse.click(box!.x + box!.width / 2 - 35, box!.y + 7)
  const baseline = page.getByRole('checkbox', { name: '显示 baseline.h', exact: true })
  const candidate = page.getByRole('checkbox', { name: '显示 candidate.h', exact: true })
  await expect(baseline).not.toBeChecked()
  await expect(candidate).toBeChecked()
  await page.mouse.click(box!.x + box!.width / 2 - 35, box!.y + 7)
  await expect(baseline).toBeChecked()

  await page.getByTestId('curve-baseline.h').click()
  const limits = page.locator('.inspector fieldset').first().locator('input')
  await limits.nth(0).fill('-5')
  await limits.nth(0).press('Tab')
  await limits.nth(1).fill('25')
  const queried = page.waitForRequest((request) => {
    const url = new URL(request.url())
    return (
      url.pathname === '/api/series' &&
      url.searchParams.get('xmin') === '-5' &&
      url.searchParams.get('xmax') === '25'
    )
  })
  await limits.nth(1).press('Tab')
  await queried
  // Probe the rendered axis, not just the request/config: 25% of [-5,25] is 2.5.
  const probe = page.waitForRequest((request) => request.url().includes('exact=1'))
  await page.mouse.click(box!.x + 65 + (box!.width - 130) * 0.25, box!.y + 100)
  const x = Number(new URL((await probe).url()).searchParams.get('x'))
  expect(x).toBeCloseTo(2.5, 1)
  const [download] = await Promise.all([
    page.waitForEvent('download'),
    page.getByRole('button', { name: '导出 Python' }).click(),
  ])
  const path = await download.path()
  expect(path).not.toBeNull()
  const { execFileSync } = await import('node:child_process')
  const report = execFileSync(
    'uv',
    [
      'run',
      '--project',
      '../../..',
      '--no-sync',
      'python',
      '-c',
      `
import json, runpy
from pathlib import Path
from fly_ruler_std.runtime import plot
config = runpy.run_path(${JSON.stringify(path)})['presentation']
example = runpy.run_path(str(Path('../examples/std/plot.py').resolve()))
view = example['build_view']()
view.apply(config)
panel = view.presentation.panels[0]
assert panel.x_min == -5 and panel.x_max == 25
assert view.presentation.curves['baseline.h'].label == 'Same'
assert view.presentation.curves['candidate.h'].label == 'Same'
print(json.dumps({'range': [panel.x_min, panel.x_max], 'presentation': view.presentation.model_dump()}))
`,
    ],
    { encoding: 'utf8' },
  )
  const restored = JSON.parse(report)
  expect(restored.range).toEqual([-5, 25])
  await page.route('**/api/view', async (route) => {
    const response = await route.fetch()
    const description = await response.json()
    description.presentation = restored.presentation
    await route.fulfill({ response, json: description })
  })
  const restoredCurves = Promise.all(
    ['baseline.h', 'candidate.h', 'baseline.v', 'candidate.v', 'orbit', 'diagnostics'].map((id) =>
      page
        .waitForResponse((response) => {
          const url = new URL(response.url())
          return (
            url.pathname === '/api/series' &&
            url.searchParams.get('id') === id &&
            !url.searchParams.has('exact')
          )
        })
        .then((response) => response.finished()),
    ),
  )
  await page.reload()
  await restoredCurves
  await page.evaluate(
    () =>
      new Promise<void>((resolve) =>
        requestAnimationFrame(() => requestAnimationFrame(() => resolve())),
      ),
  )
  await expect(page.getByTestId('curve-baseline.h')).toContainText('Same')
  await page.getByTestId('curve-baseline.h').click()
  await expect(limits.nth(0)).toHaveValue('-5')
  await expect(limits.nth(1)).toHaveValue('25')
  const restoredProbe = page.waitForRequest((request) => request.url().includes('exact=1'))
  await page.mouse.click(box!.x + 65 + (box!.width - 130) * 0.25, box!.y + 100)
  expect(Number(new URL((await restoredProbe).url()).searchParams.get('x'))).toBeCloseTo(2.5, 1)
  await page.screenshot({ path: 'test-results/plot-identities-ranges.png', fullPage: true })
})

test('manual limits supersede zoom and samples cannot leak across selections', async ({ page }) => {
  await page.goto('/')
  const canvas = page.locator('.plot-panel').first().locator('canvas')
  await expect(canvas).toBeVisible()
  await page.getByTestId('curve-baseline.h').click()
  const box = await canvas.boundingBox()
  expect(box).not.toBeNull()
  const point = { x: box!.x + 65 + (box!.width - 130) * 0.25, y: box!.y + 100 }
  const firstSample = page.waitForResponse((response) => response.url().includes('exact=1'))
  await page.mouse.click(point.x, point.y)
  await firstSample
  await expect(page.locator('.readout')).toContainText('baseline.h')
  await page.getByTestId('curve-candidate.h').click()
  await expect(page.locator('.readout')).toHaveCount(0)

  // Hold a real query across selection changes, then allow the old response through.
  await page.getByTestId('curve-baseline.h').click()
  let release!: () => void, entered!: () => void
  const gate = new Promise<void>((resolve) => {
    release = resolve
  })
  const intercepted = new Promise<void>((resolve) => {
    entered = resolve
  })
  const routePattern = '**/api/series?*exact=1*'
  await page.route(routePattern, async (route) => {
    entered()
    await gate
    await route.continue()
  })
  const oldResponse = page.waitForResponse((response) => response.url().includes('exact=1'))
  await page.mouse.click(point.x, point.y)
  await intercepted
  await page.getByTestId('curve-candidate.h').click()
  release()
  await (await oldResponse).finished()
  await expect(page.locator('.readout')).toHaveCount(0)
  await page.unroute(routePattern)
  const currentResponse = page.waitForResponse((response) => response.url().includes('exact=1'))
  await page.mouse.click(point.x, point.y)
  await currentResponse
  await expect(page.locator('.readout')).toContainText('candidate.h')

  await canvas.hover()
  const zoomed = page.waitForRequest(
    (request) => request.url().includes('/api/series?') && request.url().includes('xmin='),
  )
  await page.mouse.wheel(0, -300)
  await zoomed
  const limits = page.locator('.inspector fieldset').first().locator('input')
  await limits.nth(0).fill('-5')
  await limits.nth(0).press('Tab')
  await limits.nth(1).fill('25')
  const linkedRequests = Promise.all(
    ['candidate.h', 'baseline.v'].map((id) =>
      page.waitForResponse((response) => {
        const url = new URL(response.url())
        return (
          url.pathname === '/api/series' &&
          url.searchParams.get('id') === id &&
          url.searchParams.get('xmin') === '-5' &&
          url.searchParams.get('xmax') === '25'
        )
      }),
    ),
  )
  await limits.nth(1).press('Tab')
  await linkedRequests
  const probe = page.waitForRequest((request) => request.url().includes('exact=1'))
  await page.mouse.click(point.x, point.y)
  expect(Number(new URL((await probe).url()).searchParams.get('x'))).toBeCloseTo(2.5, 1)
  await page.screenshot({ path: 'test-results/plot-state-fixes.png', fullPage: true })
})

test('recreated panels do not inherit a deleted panel viewport', async ({ page }) => {
  const initialData = page.waitForResponse(
    (response) =>
      response.url().includes('/api/series?') && response.url().includes('id=baseline.h'),
  )
  await page.goto('/')
  await initialData
  await page.getByTestId('curve-baseline.h').click()
  await page.getByRole('button', { name: '拆分', exact: true }).click()
  const panels = page.locator('.plot-panel')
  await expect(panels).toHaveCount(5)
  await expect(panels.last().locator('.panel-id')).toHaveText('panel-1')
  await panels.last().locator('canvas').hover()
  const zoom = page.waitForRequest((request) => {
    const url = new URL(request.url())
    return (
      url.pathname === '/api/series' &&
      url.searchParams.get('id') === 'baseline.h' &&
      url.searchParams.has('xmin')
    )
  })
  await page.mouse.wheel(0, -300)
  await zoom
  await page
    .locator('.inspector > label')
    .filter({ hasText: '合并到' })
    .locator('select')
    .selectOption('response')
  await expect(panels).toHaveCount(4)
  await page.getByTestId('curve-baseline.h').click()
  // The recreated panel must request the full curve, without the deleted viewport.
  const recreatedData = page.waitForResponse((response) => {
    const url = new URL(response.url())
    return (
      url.pathname === '/api/series' &&
      url.searchParams.get('id') === 'baseline.h' &&
      !url.searchParams.has('xmin')
    )
  })
  await page.getByRole('button', { name: '拆分', exact: true }).click()
  await expect(panels).toHaveCount(5)
  await expect(panels.last().locator('.panel-id')).toHaveText('panel-1')
  const canvas = panels.last().locator('canvas')
  await canvas.scrollIntoViewIfNeeded()
  await (await recreatedData).finished()
  await expect(panels.last().locator('.loading')).toHaveCount(0)
  await page.evaluate(
    () =>
      new Promise<void>((resolve) =>
        requestAnimationFrame(() => requestAnimationFrame(() => resolve())),
      ),
  )
  const box = await canvas.boundingBox()
  expect(box).not.toBeNull()
  const probe = page.waitForRequest((request) => request.url().includes('exact=1'))
  await page.mouse.click(box!.x + 65 + (box!.width - 130) * 0.25, box!.y + 100)
  expect(Number(new URL((await probe).url()).searchParams.get('x'))).toBeCloseTo(5, 1)
  await expect(page.locator('.inspector fieldset').first().locator('input').nth(0)).toHaveValue('')
  await expect(page.locator('.inspector fieldset').first().locator('input').nth(1)).toHaveValue('')
  await page.screenshot({ path: 'test-results/plot-panel-lifecycle.png', fullPage: true })
})

test('logarithmic x axes keep all positive samples and retain explicit limits', async ({
  page,
}) => {
  const data = page.waitForResponse((response) => new URL(response.url()).pathname === '/api/view')
  await page.goto('/')
  const description = await (await data).json()
  const metadata = description.curves['baseline.h']
  await page.getByTestId('curve-baseline.h').click()
  const limits = page.locator('.inspector fieldset').first()
  const logRequest = page.waitForResponse((response) => {
    const url = new URL(response.url())
    return (
      url.pathname === '/api/series' &&
      url.searchParams.get('id') === 'baseline.h' &&
      Number(url.searchParams.get('xmin')) === metadata.positive_xmin &&
      Number(url.searchParams.get('xmax')) === metadata.positive_xmax
    )
  })
  await limits.locator('select').selectOption('log')
  await logRequest
  const canvas = page.locator('.plot-panel').first().locator('canvas')
  const box = await canvas.boundingBox()
  expect(box).not.toBeNull()
  // Read the real logarithmic transform from the rendered chart near its right edge.
  const probe = page.waitForRequest((request) => request.url().includes('exact=1'))
  await page.mouse.click(box!.x + box!.width - 66, box!.y + 100)
  const x = Number(new URL((await probe).url()).searchParams.get('x'))
  expect(x).toBeGreaterThan(19)
  expect(x).toBeLessThanOrEqual(20)
  const linkedZoom = Promise.all(
    ['baseline.h', 'baseline.v'].map((id) =>
      page.waitForRequest((request) => {
        const url = new URL(request.url())
        return (
          url.pathname === '/api/series' &&
          url.searchParams.get('id') === id &&
          Number(url.searchParams.get('xmin')) > metadata.positive_xmin &&
          Number(url.searchParams.get('xmax')) < metadata.positive_xmax
        )
      }),
    ),
  )
  await canvas.hover()
  await page.mouse.wheel(0, -300)
  const [logZoom, linearZoom] = (await linkedZoom).map((request) => new URL(request.url()))
  expect(logZoom!.searchParams.get('xmin')).toBe(linearZoom!.searchParams.get('xmin'))
  expect(logZoom!.searchParams.get('xmax')).toBe(linearZoom!.searchParams.get('xmax'))
  const zoomProbe = page.waitForRequest((request) => request.url().includes('exact=1'))
  await page.mouse.click(box!.x + box!.width - 66, box!.y + 100)
  const zoomX = Number(new URL((await zoomProbe).url()).searchParams.get('x'))
  expect(zoomX).toBeGreaterThan(Number(logZoom!.searchParams.get('xmax')) * 0.95)
  expect(zoomX).toBeLessThanOrEqual(Number(logZoom!.searchParams.get('xmax')))
  await limits.locator('input').nth(0).fill('0.01')
  await limits.locator('input').nth(0).press('Tab')
  await limits.locator('input').nth(1).fill('100')
  const explicit = page.waitForResponse((response) => {
    const url = new URL(response.url())
    return (
      url.pathname === '/api/series' &&
      url.searchParams.get('id') === 'baseline.h' &&
      url.searchParams.get('xmin') === '0.01' &&
      url.searchParams.get('xmax') === '100'
    )
  })
  await limits.locator('input').nth(1).press('Tab')
  await explicit
  const explicitProbe = page.waitForRequest((request) => request.url().includes('exact=1'))
  await page.mouse.click(box!.x + box!.width - 66, box!.y + 100)
  expect(Number(new URL((await explicitProbe).url()).searchParams.get('x'))).toBeGreaterThan(95)
  const [download] = await Promise.all([
    page.waitForEvent('download'),
    page.getByRole('button', { name: '导出 Python' }).click(),
  ])
  const path = await download.path()
  const { execFileSync } = await import('node:child_process')
  const restored = JSON.parse(
    execFileSync(
      'uv',
      [
        'run',
        '--project',
        '../../..',
        '--no-sync',
        'python',
        '-c',
        `
import json, runpy
from pathlib import Path
config = runpy.run_path(${JSON.stringify(path)})['presentation']
view = runpy.run_path(str(Path('../examples/std/plot.py').resolve()))['build_view']()
view.apply(config)
print(view.presentation.model_dump_json())
`,
      ],
      { encoding: 'utf8' },
    ),
  )
  await page.route('**/api/view', async (route) => {
    const response = await route.fetch(),
      body = await response.json()
    body.presentation = restored
    await route.fulfill({ response, json: body })
  })
  await page.reload()
  await page.getByTestId('curve-baseline.h').click()
  await expect(limits.locator('select')).toHaveValue('log')
  await expect(limits.locator('input').nth(0)).toHaveValue('0.01')
  await expect(limits.locator('input').nth(1)).toHaveValue('100')
  const restoredProbe = page.waitForRequest((request) => request.url().includes('exact=1'))
  await page.mouse.click(box!.x + box!.width - 66, box!.y + 100)
  expect(Number(new URL((await restoredProbe).url()).searchParams.get('x'))).toBeGreaterThan(95)
  // A negative/positive XY loop uses its own positive extrema, not [1,10].
  await page.getByTestId('curve-orbit').click()
  const orbitRequest = page.waitForResponse((response) => {
    const url = new URL(response.url())
    return (
      url.pathname === '/api/series' &&
      url.searchParams.get('id') === 'orbit' &&
      Number(url.searchParams.get('xmin')) === description.curves.orbit.positive_xmin
    )
  })
  await limits.locator('select').selectOption('log')
  await (await orbitRequest).finished()
  const orbitBox = await page.locator('.plot-panel').nth(2).locator('canvas').boundingBox()
  expect(orbitBox).not.toBeNull()
  const orbitProbe = page.waitForRequest((request) => request.url().includes('exact=1'))
  await page.mouse.click(orbitBox!.x + orbitBox!.width - 66, orbitBox!.y + 100)
  const orbitX = Number(new URL((await orbitProbe).url()).searchParams.get('x'))
  expect(orbitX).toBeGreaterThan(0.95)
  expect(orbitX).toBeLessThanOrEqual(1)
  await page.screenshot({ path: 'test-results/plot-log-axis.png', fullPage: true })
})
