/**
 * 前端入口：创建 Vue 应用，装配 Pinia 与 i18n 后挂载到 `#app`。
 */
import { createApp } from 'vue'
import { createPinia } from 'pinia'
import App from './App.vue'
import StudioDocumentPanel from './components/workspace/StudioDocumentPanel.vue'
import StudioDockTab from './components/workspace/StudioDockTab.vue'
import { i18n } from './i18n'
import '@vue-flow/core/dist/style.css'
import '@vue-flow/core/dist/theme-default.css'
import './style.css'

const app = createApp(App)
app.component('StudioDocument', StudioDocumentPanel)
app.component('StudioTab', StudioDockTab)
app.use(createPinia())
app.use(i18n)
app.mount('#app')
