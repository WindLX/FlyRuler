import { expect, test } from '@playwright/test'
import { readFileSync } from 'node:fs'
import type { SystemData } from '../../src/types'

test('inspector displays inline defaults as values and expands large arrays', async ({ page }) => {
  const system: SystemData = JSON.parse(
    readFileSync(
      new URL('../../test_data/artifact/system/test_system.json', import.meta.url),
      'utf8',
    ),
  )
  const plant = system.blocks['Root.plant']!
  const ref = (values: unknown) => ({
    __flyruler_payload__: 'inline_array',
    asset_key: 'private-default-identity',
    checksum: 'private-checksum',
    values,
  })
  plant.states.x!.default_value = ref(Array(50).fill(0))
  plant.states.x!.dim = [50]
  plant.params = {
    gain: {
      ...plant.states.x!,
      name: 'gain',
      path: 'Root.plant::gain',
      kind: 'param',
      dim: [2],
      default_value: ref([1, 2]),
    },
    stiffness: {
      ...plant.states.x!,
      name: 'stiffness',
      path: 'Root.plant::stiffness',
      kind: 'param',
      dim: [50, 50],
      default_value: {
        __flyruler_payload__: 'external_array',
        dtype: 'float64',
        shape: [50, 50],
      },
    },
  }
  await page.addInitScript(() => localStorage.setItem('fr-graph-theme', 'light'))
  await page.route('**/api/system', (route) => route.fulfill({ json: system }))
  await page.goto('/')
  await page.locator('.vue-flow__node[data-id="Root.plant"]').click()
  const panel = page.locator('#inspector-panel')
  const state = panel
    .locator('.meta-card')
    .filter({ has: page.locator('.meta-card-title', { hasText: /^x$/ }) })
  const details = state.locator('details')
  await expect(details.locator('summary')).toContainText('[0, 0, 0, …]')
  await expect(details.locator('pre')).toBeHidden()
  await details.locator('summary').click()
  await expect(details.locator('pre')).toBeVisible()
  expect(JSON.parse(await details.locator('pre').innerText())).toEqual(Array(50).fill(0))
  await expect(panel).not.toContainText('__flyruler_payload__')
  await expect(panel).not.toContainText('private-checksum')
  const gain = panel
    .locator('.meta-card')
    .filter({ has: page.locator('.meta-card-title', { hasText: /^gain$/ }) })
  await expect(gain.locator('code')).toHaveText('= [1,2]')
  await expect(panel).toContainText('external array float64[50,50]')
  await details.locator('summary').click()
  await panel.screenshot({ path: '/tmp/fr-graph-inline-sidebar.png' })
})
