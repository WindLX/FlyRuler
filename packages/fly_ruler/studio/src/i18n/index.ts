/**
 * 国际化入口：装配 `vue-i18n`，按 `localStorage` 选择初始语言，并提供同步切换与翻译函数。
 */
import { createI18n } from 'vue-i18n'

import { messages } from './messages'
import { messages as graphMessages } from '@/modelgraph/i18n/messages'

const combinedMessages = {
  'zh-CN': { ...messages['zh-CN'], modelGraph: graphMessages['zh-CN'] },
  'en-US': { ...messages['en-US'], modelGraph: graphMessages['en-US'] },
}

/** 受支持的语言，取自消息表顶层键。 */
export type AppLocale = keyof typeof messages

const DEFAULT_LOCALE: AppLocale = 'zh-CN'
const STORAGE_KEY = 'fr-studio-locale'
const LEGACY_STORAGE_KEY = 'fr-plot-locale'

/** 类型守卫：判断任意值是否为受支持语言。 */
function isSupportedLocale(locale: string | null | undefined): locale is AppLocale {
  return locale === 'zh-CN' || locale === 'en-US'
}

/** 读取 `localStorage` 中保存的语言，非法或非浏览器环境回退到 `zh-CN`。 */
function resolveInitialLocale(): AppLocale {
  const saved =
    typeof window !== 'undefined'
      ? (window.localStorage.getItem(STORAGE_KEY) ??
        window.localStorage.getItem(LEGACY_STORAGE_KEY))
      : null
  if (isSupportedLocale(saved)) {
    return saved
  }
  return DEFAULT_LOCALE
}

/** 全局 i18n 实例，供 `app.use(i18n)` 与 `translate` 共用。 */
export const i18n = createI18n({
  legacy: false,
  locale: resolveInitialLocale(),
  fallbackLocale: DEFAULT_LOCALE,
  messages: combinedMessages,
})

/**
 * 切换语言：同步更新 i18n、`localStorage` 与 `<html lang>`。
 *
 * @param locale 目标语言。
 */
export function setAppLocale(locale: AppLocale): void {
  i18n.global.locale.value = locale
  if (typeof window !== 'undefined') {
    window.localStorage.setItem(STORAGE_KEY, locale)
  }
  if (typeof document !== 'undefined') {
    document.documentElement.lang = locale
  }
}

/**
 * 在非组件上下文中翻译消息键。
 *
 * @param key 消息键。
 * @param params 插值参数。
 * @returns 当前语言下的文案。
 */
export function translate(key: string, params?: Record<string, unknown>): string {
  return i18n.global.t(key, params ?? {})
}

if (typeof document !== 'undefined') {
  document.documentElement.lang = i18n.global.locale.value
}
