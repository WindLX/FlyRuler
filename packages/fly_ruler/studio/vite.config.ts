import path from 'node:path'
import { defineConfig } from 'vitest/config'
import { searchForWorkspaceRoot } from 'vite'
import vue from '@vitejs/plugin-vue'
import tailwindcss from '@tailwindcss/vite'

// https://vite.dev/config/
export default defineConfig({
  plugins: [vue(), tailwindcss()],
  resolve: {
    alias: {
      '@': path.resolve(__dirname, './src'),
      // 共享 UI 层：源码包（packages/fly_ruler/ui），由本应用的 Vite 直接编译进 dist/。
      '@ui': path.resolve(__dirname, '../ui/src'),
      // 共享层目录下没有 node_modules，裸依赖解析不到；显式指向本应用的依赖副本，
      // 既让打包器找到模块，也保证两端拿到同一份 Vue/Pinia。
      vue: path.resolve(__dirname, 'node_modules/vue'),
      'vue-i18n': path.resolve(__dirname, 'node_modules/vue-i18n'),
      pinia: path.resolve(__dirname, 'node_modules/pinia'),
      'lucide-vue-next': path.resolve(__dirname, 'node_modules/lucide-vue-next'),
    },
    // 共享层与本体必须用同一份 Vue/Pinia 实例，否则 Pinia 注入与响应式会失效。
    dedupe: ['vue', 'vue-i18n', 'pinia'],
  },
  server: {
    // 共享 UI 层的源码位于本应用目录之外，开发服务器需要显式放行该目录。
    fs: {
      allow: [searchForWorkspaceRoot(process.cwd()), path.resolve(__dirname, '../ui')],
    },
    proxy: {
      '/api': {
        target: 'http://127.0.0.1:18000',
        changeOrigin: true,
      },
    },
  },
  test: {
    environment: 'happy-dom',
    setupFiles: ['./tests/setup.ts'],
    exclude: ['**/node_modules/**', '**/dist/**', 'tests/browser/**'],
  },
})
