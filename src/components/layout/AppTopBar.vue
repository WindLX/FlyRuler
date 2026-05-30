<script setup lang="ts">
import { computed } from "vue";
import {
  Languages,
  PanelLeft,
  PanelRight,
  RefreshCw,
  SunMoon,
} from "lucide-vue-next";
import { useI18n } from "vue-i18n";
import BaseButton from "../base/BaseButton.vue";
import BaseSelect from "../base/BaseSelect.vue";
import BreadcrumbNav from "../panels/BreadcrumbNav.vue";
import { useSystemStore } from "@/stores/systemStore";
import { useUiStore } from "@/stores/uiStore";

const systemStore = useSystemStore();
const uiStore = useUiStore();
const { t, locale } = useI18n();

const locales = [
  { value: "zh-CN", label: "中文" },
  { value: "en-US", label: "English" },
] as const;

const localeModel = computed({
  get: () => locale.value,
  set: (value: string) => {
    locale.value = value;
    localStorage.setItem("fr-graph-locale", value);
  },
});

async function reload() {
  try {
    await systemStore.loadSystem();
    uiStore.pushToast({ title: t("toast.systemUpdated"), tone: "success" });
  } catch (cause) {
    uiStore.pushToast({
      title: t("errors.loadSystem"),
      description: cause instanceof Error ? cause.message : undefined,
      tone: "danger",
    });
  }
}
</script>

<template>
  <header
    class="mx-1 mb-1 mt-1 flex min-h-14 items-center justify-between gap-3 rounded-md border border-(--border-color) bg-(--panel-elevated) px-3 py-2 shadow-(--shadow-soft)"
  >
    <div class="flex min-w-0 flex-1 items-center gap-3">
      <div class="flex w-64 shrink-0 items-center gap-3">
        <div
          class="flex h-10 w-10 shrink-0 items-center justify-center rounded-md bg-(--card-bg)"
        >
          <img src="/fly_ruler.svg" alt="FlyRuler" class="h-10 w-10" />
        </div>
        <div class="min-w-0">
          <div class="flex items-center gap-2 leading-none">
            <h1 class="text-base font-semibold text-(--text-primary)">
              {{ t("common.appName") }}
            </h1>
            <span
              class="rounded bg-(--accent-soft) px-1.5 py-0.5 text-[11px] font-semibold text-(--accent)"
              >{{ t("common.workspace") }}</span
            >
          </div>
          <p class="mt-1 truncate text-xs text-(--text-muted)">
            {{ t("toolbar.description") }}
          </p>
        </div>
      </div>

      <BreadcrumbNav class="min-w-0 flex-1" />
    </div>

    <div class="flex min-w-0 flex-wrap items-center justify-end gap-2">
      <div class="toolbar-group">
        <BaseButton tone="ghost" size="sm" @click="reload">
          <RefreshCw class="h-4 w-4" />
          {{ t("common.reload") }}
        </BaseButton>
        <BaseButton
          :tone="uiStore.leftPanelOpen ? 'primary' : 'ghost'"
          size="sm"
          @click="uiStore.leftPanelOpen = !uiStore.leftPanelOpen"
        >
          <PanelLeft class="h-4 w-4" />
          {{ t("common.overview") }}
        </BaseButton>
        <BaseButton
          :tone="uiStore.rightPanelOpen ? 'primary' : 'ghost'"
          size="sm"
          @click="uiStore.rightPanelOpen = !uiStore.rightPanelOpen"
        >
          <PanelRight class="h-4 w-4" />
          {{ t("common.inspector") }}
        </BaseButton>
        <BaseButton tone="ghost" size="sm" @click="uiStore.toggleTheme()">
          <SunMoon class="h-4 w-4" />
          {{ uiStore.theme === "dark" ? t("common.dark") : t("common.light") }}
        </BaseButton>
      </div>

      <div class="toolbar-group">
        <span class="toolbar-inline-label">
          <Languages class="h-4 w-4" />
          {{ t("common.language") }}
        </span>
        <BaseSelect v-model="localeModel">
          <option v-for="l in locales" :key="l.value" :value="l.value">
            {{ l.label }}
          </option>
        </BaseSelect>
      </div>
    </div>
  </header>
</template>
