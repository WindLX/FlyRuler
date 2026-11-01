import { defineConfig } from '@playwright/test'
export default defineConfig({
  testDir: './tests/browser',
  workers: 1,
  use: {
    baseURL: 'http://127.0.0.1:18755',
    viewport: { width: 1500, height: 1000 },
    screenshot: 'only-on-failure',
    launchOptions: { executablePath: process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH },
  },
  webServer: {
    command:
      'uv run --project ../../.. --no-sync python ../examples/std/plot.py --show --port 18755 --no-open-browser',
    url: 'http://127.0.0.1:18755/api/health',
    reuseExistingServer: false,
  },
})
