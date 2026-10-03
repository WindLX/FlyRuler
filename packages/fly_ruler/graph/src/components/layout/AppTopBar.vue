<script setup lang="ts">
// 本文件职责：顶栏，提供面包屑、语言、主题、刷新与面板开合控制。
import { computed } from 'vue'
import { Languages, PanelLeft, PanelRight, RefreshCw, SunMoon } from 'lucide-vue-next'
import { useI18n } from 'vue-i18n'
import BaseButton from '../base/BaseButton.vue'
import BaseSelect from '../base/BaseSelect.vue'
import BreadcrumbNav from '../panels/BreadcrumbNav.vue'
import { useSystemStore } from '@/stores/systemStore'
import { useUiStore } from '@/stores/uiStore'

const systemStore = useSystemStore()
const uiStore = useUiStore()
const { t, locale } = useI18n()

const locales = [
  { value: 'zh-CN', label: '中文' },
  { value: 'en-US', label: 'English' },
] as const

const localeModel = computed({
  get: () => locale.value,
  set: (value: string) => {
    locale.value = value
    localStorage.setItem('fr-graph-locale', value)
  },
})

async function reload() {
  try {
    await systemStore.loadSystem()
    uiStore.pushToast({ title: t('toast.systemUpdated'), tone: 'success' })
  } catch (cause) {
    uiStore.pushToast({
      title: t('errors.loadSystem'),
      description: cause instanceof Error ? cause.message : undefined,
      tone: 'danger',
    })
  }
}
</script>

<template>
  <header
    class="mx-1 mt-1 mb-1 flex min-h-9 items-center justify-between gap-2 rounded-md border border-(--border-color) bg-(--panel-elevated) px-2 py-1 shadow-(--shadow-soft)"
  >
    <div class="flex min-w-0 flex-1 items-center gap-2">
      <div class="flex w-44 shrink-0 items-center gap-2" :title="t('toolbar.description')">
        <img src="/fly_ruler.svg" alt="FlyRuler" class="h-6 w-6 shrink-0" />
        <div class="flex min-w-0 items-center gap-1.5 leading-none">
          <h1 class="truncate text-[13px] font-semibold text-(--text-primary)">
            {{ t('common.appName') }}
          </h1>
          <span
            class="rounded bg-(--accent-soft) px-1 py-px text-[10px] font-semibold text-(--accent)"
            >{{ t('common.workspace') }}</span
          >
        </div>
      </div>

      <BreadcrumbNav class="min-w-0 flex-1" />
    </div>

    <div class="flex min-w-0 flex-wrap items-center justify-end gap-1.5">
      <div class="toolbar-group">
        <BaseButton tone="ghost" size="xs" @click="reload">
          <RefreshCw class="h-3.5 w-3.5" />
          {{ t('common.reload') }}
        </BaseButton>
        <BaseButton
          :tone="uiStore.leftPanelOpen ? 'primary' : 'ghost'"
          size="xs"
          @click="uiStore.leftPanelOpen = !uiStore.leftPanelOpen"
        >
          <PanelLeft class="h-3.5 w-3.5" />
          {{ t('common.overview') }}
        </BaseButton>
        <BaseButton
          :tone="uiStore.rightPanelOpen ? 'primary' : 'ghost'"
          size="xs"
          @click="uiStore.rightPanelOpen = !uiStore.rightPanelOpen"
        >
          <PanelRight class="h-3.5 w-3.5" />
          {{ t('common.inspector') }}
        </BaseButton>
        <BaseButton tone="ghost" size="xs" @click="uiStore.toggleTheme()">
          <SunMoon class="h-3.5 w-3.5" />
          {{ uiStore.theme === 'dark' ? t('common.dark') : t('common.light') }}
        </BaseButton>
      </div>

      <div class="toolbar-group">
        <span class="toolbar-inline-label">
          <Languages class="h-3.5 w-3.5" />
          {{ t('common.language') }}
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
