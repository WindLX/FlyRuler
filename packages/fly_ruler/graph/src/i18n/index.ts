// 模块职责：创建并导出 vue-i18n 实例，从 localStorage 恢复界面语言，并提供
// 组件外可用的翻译函数。

import { createI18n } from 'vue-i18n'
import { messages } from './messages.ts'

/** 持久化界面语言的 localStorage 键名。 */
const stored = localStorage.getItem('fr-graph-locale')
/** 缺省语言；未存储或存储值不可识别时使用。 */
const fallback = 'zh-CN'
const locale = stored === 'en-US' ? 'en-US' : fallback

/**
 * 全局 i18n 实例：使用 Composition API 模式（`legacy: false`），语言取
 * `fr-graph-locale`，仅接受 `zh-CN` 与 `en-US`，其余回退 `zh-CN`。
 */
export const i18n = createI18n({
  legacy: false,
  locale,
  fallbackLocale: fallback,
  messages,
})

/**
 * 在组件之外按 key 取翻译文案。
 *
 * @param key i18n 键，例如 `app.title`。
 * @param values 插值参数；省略时传空对象。
 * @returns 当前语言下的文案；缺失时由 vue-i18n 按 fallback 规则处理。
 */
export function translate(key: string, values?: Record<string, unknown>): string {
  const t = i18n.global.t as (key: string, values?: Record<string, unknown>) => string
  return t(key, values ?? {})
}
