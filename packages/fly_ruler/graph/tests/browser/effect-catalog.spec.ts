import { expect, test } from '@playwright/test'
import { execFileSync } from 'node:child_process'
import { fileURLToPath } from 'node:url'
import type { SystemData } from '../../src/types'

const testsRoot = fileURLToPath(new URL('../../../tests/', import.meta.url))
const python = `
import sys
from pathlib import Path
import fly_ruler_core as fr
from fly_ruler_std.runtime.graph.source import _snapshot
from core.scenarios import EffectCatalogSystem

with fr.build_options(fr.BuildOptions(include_effects=frozenset({"control"}))):
    source = EffectCatalogSystem.build("CatalogModel")
target = fr.compiler.compile(fr.compiler.prepare(source), target=fr.targets.casadi)
project = fr.projects.export(target, target=fr.targets.CppTarget(), output_dir=Path(sys.argv[1]))
sys.stdout.buffer.write(_snapshot(project.output_dir))
`

test('right inspector scopes retained and omitted effects from a C++ project', async ({
  page,
}, testInfo) => {
  const snapshot = execFileSync(
    'uv',
    [
      'run',
      '--project',
      '../../..',
      '--no-sync',
      'python',
      '-c',
      python,
      testInfo.outputPath('cpp'),
    ],
    { cwd: testsRoot },
  )
  const system: SystemData = JSON.parse(snapshot.toString('utf8'))
  await page.addInitScript(() => {
    localStorage.setItem('fr-graph-locale', 'zh-CN')
    localStorage.setItem('fr-graph-theme', 'light')
  })
  await page.route('**/api/system', (route) => route.fulfill({ json: system }))
  await page.goto('/')

  const panel = page.locator('#inspector-panel')
  const diagnostics = panel.getByRole('region', { name: /诊断量/ })
  const entry = (path: string) => diagnostics.getByRole('listitem').filter({ hasText: path })
  const node = (path: string) => page.locator(`.vue-flow__node[data-id="${path}"]`)
  await expect(diagnostics.getByRole('heading', { name: '诊断量 (5)' })).toBeVisible()
  await expect(
    diagnostics.getByRole('heading', { name: 'allocation_debug', exact: true }),
  ).toBeVisible()
  await expect(entry('Root.branch::residual')).toContainText('已裁切')
  await expect(entry('Root::summary')).toContainText('已保留')
  await panel.screenshot({ path: testInfo.outputPath('catalog.png') })

  const branch = node('Root.branch')
  await branch.click()
  await expect(diagnostics.getByRole('listitem')).toHaveCount(4)
  await expect(entry('Root::summary')).toHaveCount(0)
  await branch.dblclick()
  await expect(node('Root.branch.plant')).toBeVisible()
  await expect(diagnostics.getByRole('listitem')).toHaveCount(4)
  await expect(page.locator('.vue-flow__node[data-id*="_expr_effect_residual"]')).toHaveCount(0)
  await node('Root.branch.plant').click()
  await expect(diagnostics.getByRole('listitem')).toHaveCount(2)
  await expect(entry('Root.branch.plant::detail')).toContainText('已裁切')
  await expect(entry('Root.branch.plant::error')).toContainText('Float · m')
  await expect(entry('Root.branch.plant::error')).toContainText('跟踪误差')

  await page.locator('.vue-flow__node[data-id*="_expr_effect_command"]').click()
  await expect(diagnostics.getByRole('listitem')).toHaveCount(1)
  await expect(entry('Root.branch::command')).toContainText('已保留')
  await expect(diagnostics).not.toContainText('_expr_effect_')

  delete system.effect_catalog
  await page.reload()
  await expect(diagnostics.getByRole('heading', { name: '分组未知' })).toBeVisible()
  await expect(diagnostics.getByRole('listitem')).toHaveCount(3)
  await expect(diagnostics).not.toContainText('allocation_debug')
})
