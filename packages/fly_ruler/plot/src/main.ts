/**
 * 前端入口：创建 Vue 应用，装配 Pinia 与 i18n 后挂载到 `#app`。
 */
import { createApp } from 'vue'
import { createPinia } from 'pinia'
import App from './App.vue'
import { i18n } from './i18n'
import './style.css'

const app = createApp(App)
app.use(createPinia())
app.use(i18n)
app.mount('#app')
