import { expect, test } from '@playwright/test'

test('Python backend serves the packaged graph and real topology', async ({ page }) => {
  await page.goto('http://127.0.0.1:18746')
  await expect(page.locator('.vue-flow__node').first()).toBeVisible()
  await expect(page.locator('.vue-flow__node').filter({ hasText: 'plant' }).first()).toBeVisible()
  const health = await page.request.get('http://127.0.0.1:18746/api/health')
  expect(await health.json()).toEqual({ status: 'ok' })
  await page.screenshot({ path: '/tmp/flyruler-graph-python.png', fullPage: true })
})
