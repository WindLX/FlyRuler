import { defineConfig } from '@playwright/test'

export default defineConfig({
  testDir: './tests/browser',
  fullyParallel: true,
  preserveOutput: 'always',
  use: {
    baseURL: 'http://127.0.0.1:18745',
    viewport: { width: 1440, height: 1000 },
    launchOptions: {
      executablePath: process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH,
    },
    screenshot: 'only-on-failure',
  },
  webServer: [
    {
      command: 'pnpm exec vite --host 127.0.0.1 --port 18745 --strictPort',
      url: 'http://127.0.0.1:18745',
      reuseExistingServer: !process.env.CI,
    },
    {
      command:
        'uv run --project ../../.. --no-sync fr-graph serve --artifact test_data/artifact --port 18746 --no-open-browser',
      url: 'http://127.0.0.1:18746/api/health',
      reuseExistingServer: false,
    },
  ],
})
