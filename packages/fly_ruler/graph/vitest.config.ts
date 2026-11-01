import { mergeConfig } from 'vite'
import { defineConfig } from 'vitest/config'
import viteConfig from './vite.config'

export default mergeConfig(
  viteConfig,
  defineConfig({
    test: {
      include: ['tests/frontend/**/*_test.ts'],
      environment: 'jsdom',
      fileParallelism: false,
    },
  }),
)
