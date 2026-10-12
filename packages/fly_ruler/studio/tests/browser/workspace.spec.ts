import { expect, test } from '@playwright/test'
import { mkdtemp, mkdir, copyFile, writeFile, readFile, rm } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import { join, resolve } from 'node:path'
import { createHash } from 'node:crypto'

/** Real pointer events catch the former row-height feedback bug. */
test('resource selection, plot resize, docking and provenance survive restoration', async ({
  page,
  request,
}) => {
  const temporary = await mkdtemp(join(tmpdir(), 'studio-workflow-'))
  try {
    const dataA = join(temporary, 'experiment-a')
    const dataB = join(temporary, 'experiment-b')
    const models = join(temporary, 'models')
    await Promise.all([mkdir(dataA), mkdir(dataB), mkdir(models)])
    const fixture = resolve('tests/server/test-data/test_data.parquet')
    await Promise.all([
      copyFile(fixture, join(dataA, 'run.parquet')),
      copyFile(fixture, join(dataB, 'run.parquet')),
    ])
    const system = JSON.parse(
      await readFile(resolve('../graph/test_data/test_system.json'), 'utf8'),
    )
    system.system_outputs[0].name = 'position'
    system.system_outputs[0].path = 'Root::position'
    system.connections[1].dst = 'Root::position'
    const ir = JSON.stringify(system)
    await writeFile(join(models, 'system_ir.json'), ir)
    await writeFile(
      join(models, 'manifest.json'),
      JSON.stringify({
        schema_version: 5,
        kind: 'system',
        key: 'test-system',
        dependencies: {},
        files: {
          system_ir: {
            path: 'system_ir.json',
            checksum: createHash('sha256').update(ir).digest('hex'),
            size: Buffer.byteLength(ir),
          },
        },
      }),
    )
    await mkdir(join(models, 'program'))
    await writeFile(
      join(models, 'program', 'manifest.json'),
      JSON.stringify({
        schema_version: 5,
        kind: 'program',
        key: 'test-program',
        dependencies: { system: '../manifest.json' },
        files: {},
      }),
    )
    await writeFile(
      join(dataA, 'run_metadata.json'),
      JSON.stringify({
        compiled_model: {
          artifact_key: 'test-program',
          backend: 'NumPyBackend',
          execution_order: ['Root.plant'],
        },
      }),
    )

    await page.goto('/')
    await expect(page.getByTestId('studio-plot').first()).toBeVisible()
    const originalPage = page.getByTestId('studio-plot').first()
    const item = originalPage.locator('.grid-stack-item').first()
    await expect(item).toBeVisible()
    const before = await item.boundingBox()
    const handle = await item.locator('.ui-resizable-se').boundingBox()
    expect(before).not.toBeNull()
    expect(handle).not.toBeNull()
    await page.mouse.move(handle!.x + handle!.width / 2, handle!.y + handle!.height / 2)
    await page.mouse.down()
    await page.mouse.move(
      handle!.x + handle!.width / 2 - 160,
      handle!.y + handle!.height / 2 + 180,
      { steps: 15 },
    )
    await page.mouse.up()
    await expect
      .poll(async () => (await item.boundingBox())!.height)
      .toBeGreaterThan(before!.height + 100)
    const resized = await item.boundingBox()
    await expect
      .poll(async () => {
        const response = await request.get('/api/workspace')
        const saved = await response.json()
        return saved.workspace?.documents?.find((doc: { kind: string }) => doc.kind === 'plot')
          ?.view.charts[0].h
      })
      .toBeGreaterThan(4)
    await page.reload()
    await expect(page.getByTestId('studio-plot').first()).toBeVisible()
    await expect
      .poll(
        async () =>
          (await page
            .getByTestId('studio-plot')
            .first()
            .locator('.grid-stack-item')
            .first()
            .boundingBox())!.height,
      )
      .toBeCloseTo(resized!.height, 0)

    await page.getByRole('button', { name: /添加路径|Add resources/ }).click()
    const pathInput = page.getByTestId('resource-path')
    await pathInput.fill(temporary)
    await pathInput.press('Enter')
    await page.getByRole('button', { name: /添加当前目录|Add current directory/ }).click()
    await expect.poll(async () => (await (await request.get('/api/catalog')).json()).length).toBe(2)
    const catalog = await (await request.get('/api/catalog')).json()
    expect(new Set(catalog.map((source: { id: string }) => source.id)).size).toBe(2)
    expect(catalog.map((source: { relativePath: string }) => source.relativePath).sort()).toEqual([
      'experiment-a/run.parquet',
      'experiment-b/run.parquet',
    ])

    await page.getByRole('button', { name: '3×3', exact: true }).first().click()
    const nine = page.getByTestId('studio-plot').filter({ visible: true }).first()
    await expect(nine.locator('.grid-stack-item')).toHaveCount(9)
    await expect
      .poll(async () => {
        const saved = await (await request.get('/api/workspace')).json()
        return saved.workspace?.documents?.filter((doc: { kind: string }) => doc.kind === 'plot')
          .length
      })
      .toBe(2)
    const ninePageId = await nine.getAttribute('data-document-id')
    const moving = nine.locator('.grid-stack-item').first()
    const movingId = await moving.getAttribute('gs-id')
    const heading = await moving.locator('.chart-heading-title').boundingBox()
    const targetCell = await nine.locator('.grid-stack-item').nth(2).boundingBox()
    await page.mouse.move(heading!.x + 30, heading!.y + 8)
    await page.mouse.down()
    await page.mouse.move(targetCell!.x + targetCell!.width / 2, heading!.y + 8, { steps: 16 })
    await page.mouse.up()
    await expect.poll(async () => moving.getAttribute('gs-x')).not.toBe('0')
    await expect
      .poll(async () => {
        const saved = await (await request.get('/api/workspace')).json()
        return saved.workspace?.documents
          ?.find((doc: { id: string }) => doc.id === ninePageId)
          ?.view.charts.find((chart: { id: string }) => chart.id === movingId)?.x
      })
      .toBeGreaterThan(0)
    const tabs = page.locator('.dv-tab')
    const tabBoxes = await tabs.evaluateAll((nodes) =>
      nodes.map((node) => {
        const rect = node.getBoundingClientRect()
        return { x: rect.x, y: rect.y, w: rect.width, h: rect.height }
      }),
    )
    expect(tabBoxes.length).toBe(2)
    const dock = await page.locator('.studio-dock').boundingBox()
    await page.mouse.move(tabBoxes[0]!.x + tabBoxes[0]!.w / 2, tabBoxes[0]!.y + tabBoxes[0]!.h / 2)
    await page.mouse.down()
    await page.mouse.move(dock!.x + dock!.width - 20, dock!.y + dock!.height / 2, { steps: 20 })
    await page.mouse.up()
    await expect.poll(async () => page.locator('.dv-groupview').count()).toBe(2)
    await expect(page.getByTestId('studio-plot').filter({ visible: true })).toHaveCount(2)
    await expect
      .poll(async () => {
        const saved = await (await request.get('/api/workspace')).json()
        return (JSON.stringify(saved.workspace?.layout?.grid?.root).match(/"type":"leaf"/g) ?? [])
          .length
      })
      .toBe(2)
    await page.screenshot({ path: 'test-results/studio-workspace.png', fullPage: true })
    await page.reload()
    await expect(page.locator('.dv-groupview')).toHaveCount(2)
    await expect(page.getByTestId('studio-plot').filter({ visible: true })).toHaveCount(2)
    const source = catalog.find(
      (entry: { relativePath: string }) => entry.relativePath === 'experiment-a/run.parquet',
    )
    const linked = await (await request.get(`/api/artifact?sourceId=${source.id}`)).json()
    expect(linked.status).toBe('exact')
    const ports = await (await request.get(`/api/artifact/ports?sourceId=${source.id}`)).json()
    expect(ports.columns['y:position'].portPath).toBe('Root::position')
    await page.locator('.resource-open').filter({ hasText: 'experiment-a/run.parquet' }).click()
    await page
      .getByRole('button', { name: /输出|Output/ })
      .first()
      .click()
    await expect(page.locator('.locate-model').first()).toBeVisible()
    await page.locator('.locate-model').first().click()
    await expect(page.locator(`[data-model-resource-id="${linked.modelResourceId}"]`)).toBeVisible()
    await expect(page.locator('.vue-flow__node[data-id="__out_position"]')).toBeVisible()
    await expect
      .poll(
        async () =>
          (await page.locator('.vue-flow__node[data-id="__out_position"]').boundingBox())!.width,
      )
      .toBeGreaterThan(30)
    await expect
      .poll(async () => {
        const saved = await (await request.get('/api/workspace')).json()
        return saved.workspace.documents.find((doc: { kind: string }) => doc.kind === 'model')
          ?.selectedPortPath
      })
      .toBe('Root::position')
    const modelBeforeZoom = (
      await (await request.get('/api/workspace')).json()
    ).workspace.documents.find((doc: { kind: string }) => doc.kind === 'model')
    const model = page.locator(`[data-model-resource-id="${linked.modelResourceId}"]`)
    await model.getByRole('button', { name: /^放大$|^Zoom in$/ }).click()
    await expect
      .poll(
        async () =>
          (await (await request.get('/api/workspace')).json()).workspace.documents.find(
            (doc: { id: string }) => doc.id === modelBeforeZoom.id,
          )?.viewport.zoom,
      )
      .toBeGreaterThan(modelBeforeZoom.viewport.zoom + 0.01)
    const savedViewport = (
      await (await request.get('/api/workspace')).json()
    ).workspace.documents.find((doc: { id: string }) => doc.id === modelBeforeZoom.id).viewport
    await page.reload()
    await expect(page.locator(`[data-model-resource-id="${linked.modelResourceId}"]`)).toBeVisible()
    const restoredPane = page.locator(
      `[data-flow-id="studio-model-flow:${modelBeforeZoom.id}"] .vue-flow__transformationpane`,
    )
    await expect
      .poll(async () =>
        restoredPane.evaluate((element) => new DOMMatrix(getComputedStyle(element).transform).a),
      )
      .toBeCloseTo(savedViewport.zoom, 3)
    await expect
      .poll(async () =>
        restoredPane.evaluate((element) => new DOMMatrix(getComputedStyle(element).transform).e),
      )
      .toBeCloseTo(savedViewport.x, 1)
    await expect
      .poll(async () =>
        restoredPane.evaluate((element) => new DOMMatrix(getComputedStyle(element).transform).f),
      )
      .toBeCloseTo(savedViewport.y, 1)
    await page.screenshot({ path: 'test-results/studio-model-provenance.png', fullPage: true })
  } finally {
    await rm(temporary, { recursive: true, force: true })
  }
})

test('two scripts keep separate output pages and cancellation preserves editor drafts', async ({
  page,
  request,
}) => {
  const temporary = await mkdtemp(join(tmpdir(), 'studio-scripts-'))
  try {
    await copyFile(
      resolve('tests/server/test-data/test_data.parquet'),
      join(temporary, 'run.parquet'),
    )
    await copyFile(resolve('src/types/index.ts'), join(temporary, 'plot-api.ts'))
    const script = (label: string) =>
      `import type { PlotScript } from './plot-api.ts'\nconst create: PlotScript = (context) => {\n const source = context.sources.find(s => s.relativePath === 'run.parquet')!\n const batch = source.structure.batches[0]!\n return {version: 1, runs:[{sourceId:source.id,batch,name:'${label}',color:'#38bdf8',time:{origin:'raw',offset:0}}], charts:[{id:'chart',title:'${label}',x:0,y:0,w:12,h:4,linked:true,xLabel:'time',yLabel:'value',legend:true,curveStyles:[{curveKey:JSON.stringify([source.id,batch,'y:position']),alias:'${label}',color:'#38bdf8',linePattern:'solid',lineWidth:2,visible:true}]}],syncCharts:true,maxPoints:1600,missing:'strict'}\n}\nexport default create\n`
    await writeFile(join(temporary, 'a.ts'), script('Script A'))
    await writeFile(join(temporary, 'b.ts'), script('Script B'))
    const registered = await (
      await request.post('/api/resources', { data: { paths: [temporary] } })
    ).json()
    const a = registered.resources.find(
      (resource: { path: string }) => resource.path === join(temporary, 'a.ts'),
    )
    const b = registered.resources.find(
      (resource: { path: string }) => resource.path === join(temporary, 'b.ts'),
    )
    await page.goto('/')
    await page.locator('.resource-open').filter({ hasText: 'a.ts' }).click()
    await expect(page.locator('.monaco-editor').filter({ visible: true })).toHaveCount(1)
    await page.getByRole('button', { name: /^运行脚本$|^Run script$/ }).click()
    await expect
      .poll(async () => {
        const saved = await (await request.get('/api/workspace')).json()
        return saved.workspace?.documents?.find(
          (doc: { kind: string; scriptId?: string }) =>
            doc.kind === 'plot' && doc.scriptId === a.id,
        )?.view.charts[0].title
      })
      .toBe('Script A')
    await page.locator('.resource-open').filter({ hasText: 'b.ts' }).click()
    await page.getByRole('button', { name: /^运行脚本$|^Run script$/ }).click()
    await expect
      .poll(async () => {
        const saved = await (await request.get('/api/workspace')).json()
        return saved.workspace?.documents?.filter(
          (doc: { kind: string; scriptId?: string }) =>
            doc.kind === 'plot' && [a.id, b.id].includes(doc.scriptId),
        ).length
      })
      .toBe(2)
    const beforeEdit = (await (await request.get('/api/workspace')).json()).workspace
    const outputB = beforeEdit.documents.find(
      (doc: { kind: string; scriptId?: string }) => doc.kind === 'plot' && doc.scriptId === b.id,
    )
    const plotB = page.locator(`[data-testid="studio-plot"][data-document-id="${outputB.id}"]`)
    const curveCanvas = plotB.locator('canvas').first()
    await expect(curveCanvas).toBeVisible()
    const canvasBefore = await curveCanvas.boundingBox()
    const resize = await plotB.locator('.ui-resizable-se').boundingBox()
    await page.mouse.move(resize!.x + 4, resize!.y + 4)
    await page.mouse.down()
    await page.mouse.move(resize!.x - 120, resize!.y + 180, { steps: 15 })
    await page.mouse.up()
    await expect
      .poll(async () => (await curveCanvas.boundingBox())!.height)
      .toBeGreaterThan(canvasBefore!.height + 100)
    await plotB.locator('.chart-heading-title').click()
    await page.getByLabel(/图表标题|Chart Title/).fill('Manual B')
    await expect
      .poll(
        async () =>
          (await (await request.get('/api/workspace')).json()).workspace.documents.find(
            (doc: { id: string }) => doc.id === outputB.id,
          )?.view.charts[0].title,
      )
      .toBe('Manual B')
    await page.locator('.dv-tab').filter({ hasText: 'b.ts' }).click()
    page.once('dialog', (dialog) => dialog.dismiss())
    await page.getByRole('button', { name: /^运行脚本$|^Run script$/ }).click()
    expect(
      (await (await request.get('/api/workspace')).json()).workspace.documents.find(
        (doc: { id: string }) => doc.id === outputB.id,
      )?.view.charts[0].title,
    ).toBe('Manual B')
    await writeFile(
      join(temporary, 'b.ts'),
      "export default () => { throw new Error('deliberate-script-failure') }\n",
    )
    page.once('dialog', (dialog) => dialog.accept())
    await page.getByRole('button', { name: /^运行脚本$|^Run script$/ }).click()
    await expect(page.locator('.script-output').filter({ visible: true })).toContainText(
      'deliberate-script-failure',
    )
    expect(
      (await (await request.get('/api/workspace')).json()).workspace.documents.find(
        (doc: { id: string }) => doc.id === outputB.id,
      )?.view.charts[0].title,
    ).toBe('Manual B')
    await page.locator('.dv-tab').filter({ hasText: outputB.title }).click()
    await plotB.getByRole('button', { name: /工作区|Workspace/ }).click()
    await plotB.getByLabel(/服务器导出目录|Server export directory/).fill(join(temporary, 'export'))
    await plotB.getByRole('button', { name: /^导出 Python$|^Export Python$/ }).click()
    await expect
      .poll(async () => {
        try {
          return JSON.parse(await readFile(join(temporary, 'export', 'view.json'), 'utf8'))
            .charts[0].title
        } catch (cause) {
          if ((cause as NodeJS.ErrnoException).code === 'ENOENT') return undefined
          throw cause
        }
      })
      .toBe('Manual B')
    await page.locator('.dv-tab').filter({ hasText: 'a.ts' }).click()
    const input = page
      .locator('.monaco-editor textarea.inputarea')
      .filter({ visible: true })
      .first()
    await expect(
      page.locator('.script-document header strong').filter({ visible: true }),
    ).toHaveText('a.ts')
    await page
      .locator('.monaco-editor')
      .filter({ visible: true })
      .locator('.view-lines')
      .click({ position: { x: 80, y: 8 } })
    await expect(input).toBeFocused()
    await input.press('Control+Home')
    await input.pressSequentially('// editor draft\n')
    await expect(page.locator('.monaco-editor').filter({ visible: true })).toContainText(
      'editor draft',
    )
    page.once('dialog', (dialog) => dialog.dismiss())
    await page
      .locator('.dv-tab')
      .filter({ hasText: 'a.ts' })
      .getByRole('button', { name: /^关闭$|^Close$/ })
      .click()
    await expect(page.locator('.dv-tab').filter({ hasText: 'a.ts' })).toHaveCount(1)
    await expect(page.locator('.monaco-editor').filter({ visible: true })).toContainText(
      'editor draft',
    )
    expect(await readFile(join(temporary, 'a.ts'), 'utf8')).not.toContain('editor draft')
    page.once('dialog', (dialog) => dialog.accept())
    await page
      .locator('.dv-tab')
      .filter({ hasText: 'a.ts' })
      .getByRole('button', { name: /^关闭$|^Close$/ })
      .click()
    await expect(page.locator('.dv-tab').filter({ hasText: 'a.ts' })).toHaveCount(0)
    await page.locator('.resource-open').filter({ hasText: 'a.ts' }).click()
    await expect(page.locator('.monaco-editor').filter({ visible: true })).not.toContainText(
      'editor draft',
    )
    await page.screenshot({ path: 'test-results/studio-script-editor.png', fullPage: true })
  } finally {
    await rm(temporary, { recursive: true, force: true })
  }
})

test('deleted data keeps its plot and can be relocated through the resource library', async ({
  page,
  request,
}) => {
  const temporary = await mkdtemp(join(tmpdir(), 'studio-relocate-'))
  try {
    const original = join(temporary, 'original')
    const relocated = join(temporary, 'relocated')
    await Promise.all([mkdir(original), mkdir(relocated)])
    const data = join(original, 'run.parquet')
    await Promise.all([
      copyFile(resolve('tests/server/test-data/test_data.parquet'), data),
      copyFile(resolve('tests/server/test-data/test_data.parquet'), join(relocated, 'run.parquet')),
    ])
    const catalog = await (
      await request.post('/api/resources', { data: { paths: [original] } })
    ).json()
    const source = catalog.resources.find((resource: { path: string }) => resource.path === data)
    const view = {
      version: 1,
      runs: [
        {
          sourceId: source.id,
          batch: 0,
          name: 'Flight',
          color: '#38bdf8',
          time: { origin: 'raw', offset: 0 },
        },
      ],
      charts: [
        {
          id: 'chart',
          title: 'Retained plot',
          x: 0,
          y: 0,
          w: 12,
          h: 4,
          linked: true,
          legend: true,
          curveStyles: [
            {
              curveKey: JSON.stringify([source.id, 0, 'y:position']),
              alias: 'Position',
              color: '#38bdf8',
              linePattern: 'solid',
              lineWidth: 2,
              visible: true,
            },
          ],
        },
      ],
      syncCharts: true,
      maxPoints: 1600,
      missing: 'warn',
    }
    await request.put('/api/workspace', {
      data: {
        version: 1,
        roots: catalog.roots,
        resources: catalog.resources,
        documents: [
          { id: 'missing-data-plot', kind: 'plot', title: 'Retained plot', view, dirty: false },
        ],
        layout: null,
        activeDocumentId: 'missing-data-plot',
      },
    })
    await page.goto('/')
    await expect(page.locator('.chart-heading-title')).toHaveText('Retained plot')
    await expect(page.locator('canvas').first()).toBeVisible()
    await rm(data)
    await expect(page.locator('.missing-sources')).toBeVisible()
    await expect(page.locator('.chart-heading-title')).toHaveText('Retained plot')
    const saved = (await (await request.get('/api/workspace')).json()).workspace
    expect(saved.documents[0].view.charts[0].curveStyles[0].curveKey).toBe(
      JSON.stringify([source.id, 0, 'y:position']),
    )
    page.once('dialog', (dialog) => dialog.accept(relocated))
    await page
      .locator('.resource-list > li')
      .filter({ hasText: original })
      .getByRole('button', { name: /^重新定位$|^Relocate$/ })
      .click()
    await expect(page.locator('.missing-sources')).toHaveCount(0)
    await expect
      .poll(async () =>
        (await (await request.get('/api/catalog')).json()).some(
          (resource: { id: string; path: string }) =>
            resource.id === source.id && resource.path === join(relocated, 'run.parquet'),
        ),
      )
      .toBe(true)
    const queried = await request.post('/api/series/query', {
      data: { selections: [{ sourceId: source.id, batch: 0, column: 'y:position' }] },
    })
    expect(queried.ok()).toBe(true)
    expect((await queried.json()).series[0].points.length).toBeGreaterThan(0)
    await expect(page.locator('canvas').first()).toBeVisible()
    await page.screenshot({ path: 'test-results/studio-relocated-plot.png', fullPage: true })
  } finally {
    await rm(temporary, { recursive: true, force: true })
  }
})
