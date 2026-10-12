import { useI18n } from 'vue-i18n'

/** Keep copied graph strings under a namespace so they cannot shadow Studio labels. */
export function useModelGraphI18n() {
  const { t: translate } = useI18n()
  return {
    t: (key: string, params?: Record<string, unknown>) =>
      translate(`modelGraph.${key}`, params ?? {}),
  }
}
