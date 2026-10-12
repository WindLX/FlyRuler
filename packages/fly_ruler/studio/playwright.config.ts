import { defineConfig } from '@playwright/test'
import { mkdtempSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'

const cache = mkdtempSync(join(tmpdir(), 'fr-studio-browser-'))
export default defineConfig({
  testDir: './tests/browser',
  workers: 1,
  timeout: 30000,
  use: {
    baseURL: 'http://127.0.0.1:19024',
    viewport: { width: 1600, height: 1100 },
    launchOptions: {
      executablePath: process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE,
    },
    screenshot: 'only-on-failure',
    trace: 'retain-on-failure',
  },
  webServer: {
    command:
      'deno run --config deno.jsonc --allow-read --allow-net --allow-write --allow-env --allow-ffi --allow-run=deno server/cli.ts --port 19024',
    url: 'http://127.0.0.1:19024/api/health',
    reuseExistingServer: false,
    env: {
      XDG_CACHE_HOME: cache,
      DENO_DIR: process.env.DENO_DIR ?? join(tmpdir(), 'fr-studio-deno-cache'),
    },
  },
})
