<script setup lang="ts">
import { useI18n } from 'vue-i18n'
import { RefreshCw, Sun, Moon } from 'lucide-vue-next'
import { BaseButton } from '@ui'
import { useUiStore } from '@/stores/uiStore'
import { setAppLocale, type AppLocale } from '@/i18n'
import WorkspaceToolbar from '../workspace/WorkspaceToolbar.vue'
const ui = useUiStore()
const { t, locale } = useI18n()
defineEmits<{ reload: [] }>()
function language(event: Event) {
  setAppLocale((event.target as HTMLSelectElement).value as AppLocale)
}
</script>
<template>
  <header class="plot-topbar">
    <div class="plot-brand">
      <img src="/fly_ruler.svg" alt="" />
      <h1>FlyRuler Plot</h1>
      <span>{{ t('common.workspace') }}</span>
    </div>
    <div class="topbar-actions">
      <BaseButton
        size="sm"
        icon-only
        tone="ghost"
        :title="t('common.reload')"
        :aria-label="t('common.reload')"
        @click="$emit('reload')"
        ><RefreshCw :size="16"
      /></BaseButton>
      <WorkspaceToolbar />
      <span class="topbar-divider" />
      <BaseButton
        size="sm"
        icon-only
        tone="ghost"
        :title="ui.theme === 'dark' ? t('common.light') : t('common.dark')"
        :aria-label="ui.theme === 'dark' ? t('common.light') : t('common.dark')"
        @click="ui.toggleTheme()"
        ><Sun v-if="ui.theme === 'dark'" :size="17" /><Moon v-else :size="17"
      /></BaseButton>
      <select
        class="topbar-language"
        :value="locale"
        :aria-label="t('common.language')"
        @change="language"
      >
        <option value="zh-CN">中文</option>
        <option value="en-US">English</option>
      </select>
    </div>
  </header>
</template>
