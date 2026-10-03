<script setup lang="ts">
// 本文件职责：两端共用的顶栏。它是纯展示组件：所有状态由调用方注入、所有动作以事件抛出，
// 之间的内容（面包屑、额外按钮）通过插槽填入，因此 Graph 与 Plot 可以共用同一套字号、
// 间距、面板开关与主题按钮的观感。
//
// 文案由 `labels` 传入，组件不读多语言资源。
import { Languages, PanelLeft, PanelRight, RefreshCw, SunMoon } from 'lucide-vue-next'
import { computed } from 'vue'
import type { AppTopBarLabels, AppTopBarLocale } from '../types'
import BaseButton from './BaseButton.vue'
import BaseSelect from './BaseSelect.vue'

/**
 * 组件对外属性。
 *
 * @property appName 应用名，显示在 logo 右侧。
 * @property workspaceLabel 应用名右侧的角标文案。
 * @property description 悬停在 logo 区域时的说明。
 * @property labels 按钮与语言标签的文案。
 * @property theme 当前主题，决定主题按钮显示「深色」还是「浅色」。
 * @property leftPanelOpen 左栏是否展开。
 * @property rightPanelOpen 右栏是否展开。
 * @property locale 当前语言代码。
 * @property locales 语言下拉的选项。
 * @property logoSrc logo 图片地址；缺省时不渲染图片。
 */
const props = defineProps<{
  appName: string
  workspaceLabel: string
  description: string
  labels: AppTopBarLabels
  theme: 'light' | 'dark'
  leftPanelOpen: boolean
  rightPanelOpen: boolean
  locale: string
  locales: AppTopBarLocale[]
  logoSrc?: string
}>()

/**
 * 组件对外事件。
 *
 * @event reload 点击刷新按钮。
 * @event toggleLeft 点击左栏开关。
 * @event toggleRight 点击右栏开关。
 * @event toggleTheme 点击主题按钮。
 * @event update:locale 语言下拉变更，携带新的语言代码。
 */
const emit = defineEmits<{
  reload: []
  toggleLeft: []
  toggleRight: []
  toggleTheme: []
  'update:locale': [value: string]
}>()

/** 语言下拉的双向绑定：读当前语言，写回时以事件形式交给调用方持久化。 */
const localeModel = computed({
  get: () => props.locale,
  set: (value: string) => emit('update:locale', value),
})
</script>

<template>
  <header
    class="mx-1 mt-1 mb-1 flex min-h-9 items-center justify-between gap-2 rounded-md border border-(--border-color) bg-(--panel-elevated) px-2 py-1 shadow-(--shadow-soft)"
  >
    <div class="flex min-w-0 flex-1 items-center gap-2">
      <div class="flex w-44 shrink-0 items-center gap-2" :title="description">
        <img v-if="logoSrc" :src="logoSrc" alt="FlyRuler" class="h-6 w-6 shrink-0" />
        <div class="flex min-w-0 items-center gap-1.5 leading-none">
          <h1 class="truncate text-[13px] font-semibold text-(--text-primary)">
            {{ appName }}
          </h1>
          <span
            class="rounded bg-(--accent-soft) px-1 py-px text-[10px] font-semibold text-(--accent)"
            >{{ workspaceLabel }}</span
          >
        </div>
      </div>

      <slot name="center" />
    </div>

    <div class="flex min-w-0 flex-wrap items-center justify-end gap-1.5">
      <div class="toolbar-group">
        <BaseButton tone="ghost" size="xs" @click="emit('reload')">
          <RefreshCw class="h-3.5 w-3.5" />
          {{ labels.reload }}
        </BaseButton>
        <BaseButton
          :tone="leftPanelOpen ? 'primary' : 'ghost'"
          size="xs"
          @click="emit('toggleLeft')"
        >
          <PanelLeft class="h-3.5 w-3.5" />
          {{ labels.overview }}
        </BaseButton>
        <BaseButton
          :tone="rightPanelOpen ? 'primary' : 'ghost'"
          size="xs"
          @click="emit('toggleRight')"
        >
          <PanelRight class="h-3.5 w-3.5" />
          {{ labels.inspector }}
        </BaseButton>
        <BaseButton tone="ghost" size="xs" @click="emit('toggleTheme')">
          <SunMoon class="h-3.5 w-3.5" />
          {{ theme === 'dark' ? labels.dark : labels.light }}
        </BaseButton>
      </div>

      <slot name="actions" />

      <div class="toolbar-group">
        <span class="toolbar-inline-label">
          <Languages class="h-3.5 w-3.5" />
          {{ labels.language }}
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
