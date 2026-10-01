<script setup lang="ts">
/**
 * 工作区工具栏：重载目录、开合面板、图表同步、主题与语言切换、查询时间窗与新建图表。
 */
import { computed, ref, watch } from 'vue'
import {
  Check,
  Link2,
  Languages,
  MoveHorizontal,
  PanelLeft,
  Plus,
  RefreshCw,
  Rows3,
  SunMoon,
} from 'lucide-vue-next'
import { useI18n } from 'vue-i18n'

import BaseButton from '../base/BaseButton.vue'
import BaseSelect from '../base/BaseSelect.vue'
import BaseStatBadge from '../base/BaseStatBadge.vue'

import { setAppLocale, type AppLocale } from '@/i18n'
import { useCatalogStore } from '@/stores/catalogStore'
import { useChartStore } from '@/stores/chartStore'
import { useSeriesStore } from '@/stores/seriesStore'
import { useUiStore } from '@/stores/uiStore'

const catalogStore = useCatalogStore()
const chartStore = useChartStore()
const seriesStore = useSeriesStore()
const uiStore = useUiStore()
const { t, locale } = useI18n()

const activeRange = computed(() => catalogStore.activeTimeRange)
/** 语言选择器的双向绑定，写入时同步切换全局语言。 */
const localeModel = computed({
  get: () => locale.value,
  set: (value: string) => setAppLocale(value as AppLocale),
})
const start = ref(0)
const end = ref(100)

watch(
  activeRange,
  (range) => {
    if (!seriesStore.queryWindow) {
      start.value = range.min
      end.value = range.max
    }
  },
  { immediate: true },
)

watch(
  () => seriesStore.queryWindow,
  (window) => {
    if (window) {
      start.value = window.start
      end.value = window.end
    }
  },
  { immediate: true },
)

/** 应用输入框中的查询时间窗并提示。 */
function applyWindow() {
  seriesStore.setQueryWindow({
    start: Number(start.value),
    end: Number(end.value),
  })
  uiStore.pushToast({
    title: t('toolbar.windowUpdatedTitle'),
    description: t('toolbar.windowUpdatedDescription', {
      start: start.value,
      end: end.value,
    }),
    tone: 'info',
  })
}

/** 反转多图缩放同步开关。 */
function toggleSync() {
  chartStore.setSyncCharts(!chartStore.syncCharts)
}

/** 新建一张空白图表。 */
function createEmptyChart() {
  chartStore.addChart()
}

/**
 * 重载目录：刷新目录、重新拉取已加载数据源的结构，并让曲线缓存失效后提示结果。
 */
async function handleReload() {
  try {
    await catalogStore.loadCatalog()

    const loadedSourceIds = Object.keys(catalogStore.loadedSources)
    for (const sourceId of loadedSourceIds) {
      await catalogStore.ensureSourceLoaded(sourceId)
    }

    seriesStore.invalidateCache()

    uiStore.pushToast({
      title: t('toolbar.reloadTitle'),
      description: t('toolbar.reloadDescription'),
      tone: 'success',
    })
  } catch {
    uiStore.pushToast({
      title: t('toolbar.reloadFailedTitle'),
      description: t('toolbar.reloadFailedDescription'),
      tone: 'danger',
    })
  }
}
</script>

<template>
  <header class="app-toolbar">
    <div class="toolbar-brand">
      <img src="/fly_ruler.svg" alt="FlyRuler" />
      <h1>{{ t('common.appName') }}</h1>
      <BaseStatBadge tone="accent">{{ t('common.workspace') }}</BaseStatBadge>
    </div>

    <div class="toolbar-actions">
      <div class="toolbar-group">
        <BaseButton tone="ghost" size="sm" :title="t('common.reload')" @click="handleReload">
          <RefreshCw class="h-3.5 w-3.5" />
        </BaseButton>
        <BaseButton
          tone="ghost"
          size="sm"
          :title="t('common.sources')"
          @click="uiStore.setPanelState('leftPanelOpen', !uiStore.leftPanelOpen)"
        >
          <PanelLeft class="h-3.5 w-3.5" />
        </BaseButton>
        <BaseButton
          tone="ghost"
          size="sm"
          :title="t('common.basket')"
          @click="uiStore.setPanelState('basketOpen', !uiStore.basketOpen)"
        >
          <Rows3 class="h-3.5 w-3.5" />
        </BaseButton>
        <BaseButton
          tone="ghost"
          size="sm"
          :title="chartStore.syncCharts ? t('common.linked') : t('common.unlinked')"
          @click="toggleSync"
        >
          <Link2 class="h-3.5 w-3.5" />
        </BaseButton>
        <BaseButton
          tone="ghost"
          size="sm"
          :title="uiStore.theme === 'dark' ? t('common.dark') : t('common.light')"
          @click="uiStore.toggleTheme()"
        >
          <SunMoon class="h-3.5 w-3.5" />
        </BaseButton>
      </div>

      <div class="toolbar-group">
        <span class="toolbar-inline-label">
          <Languages class="h-3.5 w-3.5" />
        </span>
        <BaseSelect v-model="localeModel">
          <option value="zh-CN">{{ t('common.localeZhCN') }}</option>
          <option value="en-US">{{ t('common.localeEnUS') }}</option>
        </BaseSelect>
      </div>

      <div class="toolbar-group">
        <span class="toolbar-inline-label">
          <MoveHorizontal class="h-3.5 w-3.5" />
        </span>
        <input v-model.number="start" type="number" step="0.1" class="toolbar-input mono w-20" />
        <span class="text-(--text-muted)">-</span>
        <input v-model.number="end" type="number" step="0.1" class="toolbar-input mono w-20" />
        <BaseButton size="sm" tone="primary" @click="applyWindow">
          <Check class="h-3.5 w-3.5" />
        </BaseButton>
      </div>

      <BaseButton tone="primary" size="sm" @click="createEmptyChart">
        <Plus class="h-3.5 w-3.5" />
        {{ t('common.newChart') }}
      </BaseButton>
    </div>
  </header>
</template>
