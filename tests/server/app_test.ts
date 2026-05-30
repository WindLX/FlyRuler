import { assertEquals, assertExists, assertStringIncludes } from '@std/assert'
import { createPlotApplication } from '../../server/app.ts'
import { clearCache, getCacheDir } from '../../server/cache.ts'
import { join } from '@std/path'

Deno.test('DELETE /api/cache returns success with path and removed count', async () => {
  const tmpDir = await Deno.makeTempDir({ prefix: 'fly-ruler-app-test-' })
  const dataDir = join(tmpDir, 'data')
  await Deno.mkdir(dataDir)

  const { app, close } = await createPlotApplication({
    dataDir,
    rootDir: tmpDir,
    host: '127.0.0.1',
    port: 0,
  })

  // Pre-populate cache with a file so we can verify it clears
  const cacheDir = getCacheDir()
  await Deno.mkdir(join(cacheDir, 'workspaces'), { recursive: true })
  await Deno.writeTextFile(join(cacheDir, 'workspaces', 'test.json'), '{}')

  const req = new Request('http://localhost/api/cache', { method: 'DELETE' })
  const res = await app.fetch(req)

  assertEquals(res.status, 200)
  const body = await res.json()
  assertEquals(body.status, 'ok')
  assertStringIncludes(body.message, 'Cache cleared')
  assertEquals(body.path, cacheDir)
  assertExists(body.removed)
  assertEquals(typeof body.removed, 'number')

  await close()
  await Deno.remove(tmpDir, { recursive: true })
})

Deno.test('DELETE /api/cache works on empty cache', async () => {
  const tmpDir = await Deno.makeTempDir({ prefix: 'fly-ruler-app-test-' })
  const dataDir = join(tmpDir, 'data')
  await Deno.mkdir(dataDir)

  // Clear cache first so it's empty
  await clearCache()

  const { app, close } = await createPlotApplication({
    dataDir,
    rootDir: tmpDir,
    host: '127.0.0.1',
    port: 0,
  })

  const req = new Request('http://localhost/api/cache', { method: 'DELETE' })
  const res = await app.fetch(req)

  assertEquals(res.status, 200)
  const body = await res.json()
  assertEquals(body.status, 'ok')
  assertEquals(body.removed, 0)

  await close()
  await Deno.remove(tmpDir, { recursive: true })
})

Deno.test('GET /api/health returns ok with data_dir', async () => {
  const tmpDir = await Deno.makeTempDir({ prefix: 'fly-ruler-app-test-' })
  const dataDir = join(tmpDir, 'data')
  await Deno.mkdir(dataDir)

  const {
    app,
    dataDir: _appDataDir,
    close,
  } = await createPlotApplication({
    dataDir,
    rootDir: tmpDir,
    host: '127.0.0.1',
    port: 0,
  })

  const req = new Request('http://localhost/api/health')
  const res = await app.fetch(req)

  assertEquals(res.status, 200)
  const body = await res.json()
  assertEquals(body.status, 'ok')
  assertStringIncludes(body.data_dir, 'data')

  await close()
  await Deno.remove(tmpDir, { recursive: true })
})
