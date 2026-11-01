<script setup lang="ts">
import { computed } from 'vue'
import { useView } from '@/stores/view'
import { t } from '@/i18n'
const store = useView()
const panel = computed(() =>
  store.data?.presentation.panels.find((p) => p.id === store.selectedPanel),
)
const curve = computed(() => store.data?.presentation.curves[store.selectedCurve])
function numeric(event: Event): number | null {
  const value = (event.target as HTMLInputElement).value
  return value === '' ? null : Number(value)
}
function setLimit(axis: 'x' | 'y', edge: 'min' | 'max', event: Event) {
  const target = panel.value
  if (!target) return
  const value = numeric(event)
  if (axis === 'x') store.setXLimit(target, edge, value)
  else target[edge === 'min' ? 'y_min' : 'y_max'] = value
}
</script>
<template>
  <aside class="inspector">
    <div class="section-heading">{{ t('properties') }}</div>
    <div v-if="store.exact" class="readout">
      <span class="eyebrow">{{ store.exact.curve }}</span
      ><br /><strong>{{ t('exact') }} #{{ store.exact.index }}</strong
      ><code>x = {{ store.exact.x }}<br />y = {{ store.exact.y }}</code>
    </div>
    <template v-if="panel">
      <span class="eyebrow">{{ panel.id }}</span>
      <label>{{ t('title') }}<input v-model="panel.title" data-testid="panel-title" /></label>
      <div class="two">
        <label>{{ t('x') }}<input v-model="panel.x_label" /></label
        ><label>{{ t('y') }}<input v-model="panel.y_label" /></label>
      </div>
      <label>{{ t('right') }}<input v-model="panel.right_label" /></label>
      <label
        >{{ t('link')
        }}<input
          :value="panel.x_link ?? ''"
          :placeholder="t('independent')"
          @input="panel.x_link = ($event.target as HTMLInputElement).value || null"
      /></label>
      <div class="two">
        <label
          >{{ t('height')
          }}<input v-model.number="panel.height" type="number" min="220" max="1200" /></label
        ><label>{{ t('legend') }}<input v-model="panel.legend" type="checkbox" /></label>
      </div>
      <fieldset v-for="axis in ['x', 'y'] as const" :key="axis">
        <legend>{{ axis === 'x' ? t('x') : t('y') }}</legend>
        <div class="two">
          <label
            >{{ t('minimum')
            }}<input
              type="number"
              :value="panel[`${axis}_min`] ?? ''"
              @change="setLimit(axis, 'min', $event)" /></label
          ><label
            >{{ t('maximum')
            }}<input
              type="number"
              :value="panel[`${axis}_max`] ?? ''"
              @change="setLimit(axis, 'max', $event)"
          /></label>
        </div>
        <label
          >{{ t('scale')
          }}<select v-model="panel[`${axis}_scale`]">
            <option value="linear">linear</option>
            <option value="log">log</option>
          </select></label
        >
      </fieldset>
      <label
        >{{ t('merge')
        }}<select
          value=""
          @change="store.merge(panel!.id, ($event.target as HTMLSelectElement).value)"
        >
          <option value="">—</option>
          <option
            v-for="target in store.data?.presentation.panels.filter((p) => p.id !== panel?.id)"
            :key="target.id"
            :value="target.id"
          >
            {{ target.title || target.id }}
          </option>
        </select></label
      >
    </template>
    <div class="section-heading spaced">{{ t('curves') }}</div>
    <template v-if="curve">
      <span class="eyebrow">{{ store.selectedCurve }}</span>
      <label>{{ t('label') }}<input v-model="curve.label" data-testid="curve-label" /></label>
      <div class="two">
        <label
          >{{ t('color')
          }}<input v-model="curve.color" type="color" data-testid="curve-color" /></label
        ><label
          >{{ t('width')
          }}<input v-model.number="curve.width" type="number" min="0.5" max="20" step="0.5"
        /></label>
      </div>
      <div class="two">
        <label
          >{{ t('pattern')
          }}<select v-model="curve.line">
            <option>solid</option>
            <option>dashed</option>
            <option>dotted</option>
          </select></label
        ><label
          >{{ t('step')
          }}<select v-model="curve.step">
            <option :value="null">{{ t('none') }}</option>
            <option>start</option>
            <option>middle</option>
            <option>end</option>
          </select></label
        >
      </div>
      <div class="two">
        <label>{{ t('visible') }}<input v-model="curve.visible" type="checkbox" /></label
        ><label>{{ t('marker') }}<input v-model="curve.marker" type="checkbox" /></label>
      </div>
      <label
        >{{ t('axis')
        }}<select v-model="curve.axis">
          <option>left</option>
          <option>right</option>
        </select></label
      >
      <label
        >{{ t('move')
        }}<select
          :value="panel?.id"
          data-testid="move-curve"
          @change="store.move(store.selectedCurve, ($event.target as HTMLSelectElement).value)"
        >
          <option
            v-for="target in store.data?.presentation.panels"
            :key="target.id"
            :value="target.id"
          >
            {{ target.title || target.id }}
          </option>
        </select></label
      >
      <button class="wide" @click="store.split(store.selectedCurve)">{{ t('split') }}</button>
    </template>
    <p v-else class="muted">{{ t('select') }}</p>
  </aside>
</template>
