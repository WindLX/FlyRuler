import { createI18n } from "vue-i18n";
import { messages } from "./messages";

const stored = localStorage.getItem("fr-graph-locale");
const fallback = "zh-CN";
const locale = stored === "en-US" ? "en-US" : fallback;

export const i18n = createI18n({
  legacy: false,
  locale,
  fallbackLocale: fallback,
  messages,
});

export function translate(
  key: string,
  values?: Record<string, unknown>,
): string {
  const t = i18n.global.t as (
    key: string,
    values?: Record<string, unknown>,
  ) => string;
  return t(key, values ?? {});
}
