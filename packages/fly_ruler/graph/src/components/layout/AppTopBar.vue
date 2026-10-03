<script setup lang="ts">
// 本文件职责：Graph 顶栏。外观由共享 UI 层（`@ui` 的 `AppTopBar`）提供，这里只把 Graph 自己
// 的状态与文案接上去：系统 store 的重新加载、界面 store 的面板与主题开关、语言的持久化。
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import { AppTopBar } from '@ui'
import BreadcrumbNav from '../panels/BreadcrumbNav.vue'
import { useSystemStore } from '@/stores/systemStore'
import { useUiStore } from '@/stores/uiStore'

const systemStore = useSystemStore()
const uiStore = useUiStore()
const { t, locale } = useI18n()

/** 语言下拉的选项；标签用各自语言的自称，不随界面语言变化。 */
const locales = [
  { value: 'zh-CN', label: '中文' },
  { value: 'en-US', label: 'English' },
]

/** 顶栏按钮的文案，由应用侧的多语言资源提供（共享层不读多语言）。 */
const labels = computed(() => ({
  reload: t('common.reload'),
  overview: t('common.overview'),
  inspector: t('common.inspector'),
  dark: t('common.dark'),
  light: t('common.light'),
  language: t('common.language'),
}))

/**
 * 切换界面语言并持久化到 localStorage，下次打开沿用同一语言。
 *
 * @param value 新的语言代码，例如 `zh-CN`。
 */
function setLocale(value: string) {
  locale.value = value
  localStorage.setItem('fr-graph-locale', value)
}

/** 重新加载系统数据；成功与失败都以浮层提示告知用户。 */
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
  <AppTopBar
    :app-name="t('common.appName')"
    :workspace-label="t('common.workspace')"
    :description="t('toolbar.description')"
    :labels="labels"
    :theme="uiStore.theme"
    :left-panel-open="uiStore.leftPanelOpen"
    :right-panel-open="uiStore.rightPanelOpen"
    :locale="locale"
    :locales="locales"
    logo-src="/fly_ruler.svg"
    @reload="reload"
    @toggle-left="uiStore.toggleLeftPanel()"
    @toggle-right="uiStore.toggleRightPanel()"
    @toggle-theme="uiStore.toggleTheme()"
    @update:locale="setLocale"
  >
    <template #center>
      <BreadcrumbNav class="min-w-0 flex-1" />
    </template>
  </AppTopBar>
</template>
