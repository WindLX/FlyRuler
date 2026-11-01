<script setup lang="ts">
import { onMounted, shallowRef } from 'vue'
import { useView } from '@/stores/view'
import { t, locale } from '@/i18n'
import ChartPanel from '@/components/ChartPanel.vue'
import Inspector from '@/components/Inspector.vue'
const store = useView(),
  includeZoom = shallowRef(false)
onMounted(() => store.load())
function selectCurve(panel: string, curve: string) {
  store.selectedPanel = panel
  store.selectedCurve = curve
}
</script>
<template>
  <div class="app-shell">
    <header class="topbar">
      <div class="brand">
        <img src="/fly_ruler.svg" alt="" /><strong>FlyRuler <span>Plot</span></strong
        ><span class="subtitle">{{ t('subtitle') }}</span>
      </div>
      <div class="actions">
        <label class="inline"><input v-model="includeZoom" type="checkbox" />{{ t('zoom') }}</label
        ><button @click="locale = locale === 'zh' ? 'en' : 'zh'">
          {{ locale === 'zh' ? 'EN' : '中文' }}</button
        ><button class="primary" :disabled="!store.data" @click="store.download(includeZoom)">
          ↓ {{ t('export') }}
        </button>
      </div>
    </header>
    <div v-if="store.error" role="alert" class="error" @click="store.error = ''">
      {{ store.error }} ×
    </div>
    <main v-if="store.data" class="workspace">
      <nav class="outline">
        <div class="section-heading">
          {{ t('panels') }} <span>{{ store.data.presentation.panels.length }}</span>
        </div>
        <div
          v-for="panel in store.data.presentation.panels"
          :key="panel.id"
          class="outline-panel"
          :class="{ selected: store.selectedPanel === panel.id }"
        >
          <div class="outline-title">
            <button @click="store.selectedPanel = panel.id">{{ panel.title || panel.id }}</button
            ><button :title="t('up')" @click="store.reorder(panel.id, -1)">↑</button
            ><button :title="t('down')" @click="store.reorder(panel.id, 1)">↓</button>
          </div>
          <div
            v-for="id in panel.curves"
            :key="id"
            class="curve-row"
            :class="{ selected: store.selectedCurve === id }"
          >
            <input
              v-model="store.data.presentation.curves[id]!.visible"
              type="checkbox"
              :aria-label="`${t('visible')} ${id}`"
            />
            <button :data-testid="`curve-${id}`" @click="selectCurve(panel.id, id)">
              <i :style="{ background: store.data.presentation.curves[id]!.color }" />{{
                store.data.presentation.curves[id]!.label
              }}<small>{{ store.data.curves[id]!.points.toLocaleString() }}</small>
            </button>
            <button
              class="curve-order"
              :title="t('up')"
              @click="store.reorderCurve(panel.id, id, -1)"
            >
              ↑
            </button>
            <button
              class="curve-order"
              :title="t('down')"
              @click="store.reorderCurve(panel.id, id, 1)"
            >
              ↓
            </button>
          </div>
        </div>
        <button class="wide new-panel" @click="store.addPanel()">＋ {{ t('add') }}</button>
        <label class="columns"
          >{{ t('columns')
          }}<select v-model.number="store.data.presentation.columns">
            <option v-for="n in 4" :key="n" :value="n">{{ n }}</option>
          </select></label
        >
      </nav>
      <div class="canvas">
        <div class="canvas-heading">
          <span
            >{{ t('curves') }} <b>{{ Object.keys(store.data.curves).length }}</b></span
          ><code>runtime.plot</code>
        </div>
        <div class="chart-grid" :style="{ '--columns': store.data.presentation.columns }">
          <ChartPanel
            v-for="panel in store.data.presentation.panels"
            :key="panel.id"
            :panel="panel"
          />
        </div>
        <p v-if="!store.data.presentation.panels.length" class="muted">{{ t('empty') }}</p>
      </div>
      <Inspector />
    </main>
  </div>
</template>
