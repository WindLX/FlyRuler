<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import {
  Check,
  Link2,
  Languages,
  MoveHorizontal,
  PanelLeft,
  Pause,
  Play,
  Plus,
  Radio,
  RefreshCw,
  Rows3,
  SunMoon,
  Trash2,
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

function toggleSync() {
  chartStore.setSyncCharts(!chartStore.syncCharts)
}

function createEmptyChart() {
  chartStore.addChart()
}

function toggleLivePaused() {
  seriesStore.setLivePaused(!seriesStore.livePaused)
}

function toggleLiveFollowLatest() {
  seriesStore.setLiveFollowLatest(!seriesStore.liveFollowLatest)
}

function clearLiveCurves() {
  const liveSourceIds = catalogStore.catalog
    .filter((source) => source.metadata?.live)
    .map((source) => source.id)
  seriesStore.clearLiveCache(liveSourceIds)
  uiStore.pushToast({
    title: t('toolbar.clearLiveCache'),
    tone: 'info',
  })
}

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
  <header
    class="mx-1 mt-1 mb-1 flex min-h-14 items-center justify-between gap-3 rounded-md border border-(--border-color) bg-(--panel-elevated) px-3 py-2 shadow-(--shadow-soft)"
  >
    <div class="flex min-w-0 items-center gap-3">
      <div class="flex h-10 w-10 shrink-0 items-center justify-center rounded-md bg-(--card-bg)">
        <img src="/fly_ruler.svg" alt="FlyRuler" class="h-10 w-10" />
      </div>
      <div class="min-w-0">
        <div class="flex items-center gap-2 leading-none">
          <h1 class="text-base font-semibold text-(--text-primary)">{{ t('common.appName') }}</h1>
          <BaseStatBadge tone="accent">{{ t('common.workspace') }}</BaseStatBadge>
        </div>
        <p class="mt-1 truncate text-xs text-(--text-muted)">
          {{ t('toolbar.description') }}
        </p>
      </div>
    </div>

    <div class="flex min-w-0 flex-1 flex-wrap items-center justify-end gap-2">
      <div class="toolbar-group">
        <BaseButton tone="ghost" size="sm" @click="handleReload">
          <RefreshCw class="h-4 w-4" />
          {{ t('common.reload') }}
        </BaseButton>
        <BaseButton
          tone="ghost"
          size="sm"
          @click="uiStore.setPanelState('leftPanelOpen', !uiStore.leftPanelOpen)"
        >
          <PanelLeft class="h-4 w-4" />
          {{ t('common.sources') }}
        </BaseButton>
        <BaseButton
          tone="ghost"
          size="sm"
          @click="uiStore.setPanelState('basketOpen', !uiStore.basketOpen)"
        >
          <Rows3 class="h-4 w-4" />
          {{ t('common.basket') }}
        </BaseButton>
        <BaseButton tone="ghost" size="sm" @click="toggleSync">
          <Link2 class="h-4 w-4" />
          {{ chartStore.syncCharts ? t('common.linked') : t('common.unlinked') }}
        </BaseButton>
        <BaseButton tone="ghost" size="sm" @click="uiStore.toggleTheme()">
          <SunMoon class="h-4 w-4" />
          {{ uiStore.theme === 'dark' ? t('common.dark') : t('common.light') }}
        </BaseButton>
      </div>

      <div class="toolbar-group">
        <BaseButton tone="ghost" size="sm" @click="toggleLivePaused">
          <Play v-if="seriesStore.livePaused" class="h-4 w-4" />
          <Pause v-else class="h-4 w-4" />
          {{ seriesStore.livePaused ? t('toolbar.resumeLive') : t('toolbar.pauseLive') }}
        </BaseButton>
        <BaseButton tone="ghost" size="sm" @click="toggleLiveFollowLatest">
          <Radio class="h-4 w-4" />
          {{
            seriesStore.liveFollowLatest ? t('toolbar.followLiveOn') : t('toolbar.followLiveOff')
          }}
        </BaseButton>
        <BaseButton tone="ghost" size="sm" @click="clearLiveCurves">
          <Trash2 class="h-4 w-4" />
          Clear live
        </BaseButton>
      </div>

      <div class="toolbar-group">
        <span class="toolbar-inline-label">
          <Languages class="h-4 w-4" />
          {{ t('common.language') }}
        </span>
        <BaseSelect v-model="localeModel">
          <option value="zh-CN">{{ t('common.localeZhCN') }}</option>
          <option value="en-US">{{ t('common.localeEnUS') }}</option>
        </BaseSelect>
      </div>

      <div class="toolbar-group">
        <span class="toolbar-inline-label">
          <MoveHorizontal class="h-4 w-4" />
          {{ t('common.view') }}
        </span>
        <input v-model.number="start" type="number" step="0.1" class="toolbar-input mono w-24" />
        <span class="text-(--text-muted)">-</span>
        <input v-model.number="end" type="number" step="0.1" class="toolbar-input mono w-24" />
        <BaseButton size="sm" tone="primary" @click="applyWindow">
          <Check class="h-4 w-4" />
          {{ t('common.apply') }}
        </BaseButton>
      </div>

      <BaseButton tone="primary" @click="createEmptyChart">
        <Plus class="h-4 w-4" />
        {{ t('common.newChart') }}
      </BaseButton>
    </div>
  </header>
</template>
