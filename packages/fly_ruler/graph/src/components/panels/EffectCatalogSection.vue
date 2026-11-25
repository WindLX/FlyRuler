<script setup lang="ts">
import { computed } from 'vue'
import { Activity } from 'lucide-vue-next'
import { useI18n } from 'vue-i18n'
import type { EffectRow } from '@/utils/effectCatalog'
import MarkdownDescription from '../base/MarkdownDescription.vue'

const props = defineProps<{ rows: EffectRow[] }>()
const { t } = useI18n()

const groups = computed(() => {
  const byGroup = new Map<string | null, EffectRow[]>()
  for (const row of props.rows) {
    const members = byGroup.get(row.group)
    if (members) members.push(row)
    else byGroup.set(row.group, [row])
  }
  return [...byGroup].sort(([a], [b]) => (a ?? '').localeCompare(b ?? ''))
})
</script>

<template>
  <section
    v-if="groups.length"
    class="space-y-2 border-b border-(--border-color) px-2.5 py-2"
    aria-labelledby="effect-catalog-heading"
  >
    <h2
      id="effect-catalog-heading"
      class="flex items-center gap-1.5 text-[11px] font-semibold tracking-wide text-(--text-muted) uppercase"
    >
      <Activity class="h-3 w-3 text-(--accent)" aria-hidden="true" />
      {{ t('inspector.effects') }} ({{ rows.length }})
    </h2>
    <div v-for="[group, members] in groups" :key="group === null ? 'unknown:' : `group:${group}`">
      <h3 class="mb-1 font-mono text-[11px] font-medium wrap-anywhere text-(--text-primary)">
        {{ group ?? t('inspector.effectGroupUnknown') }}
      </h3>
      <ul class="space-y-1">
        <li
          v-for="effect in members"
          :key="effect.path"
          class="rounded border border-(--border-color) bg-(--card-bg) px-2 py-1.5"
        >
          <div class="flex flex-wrap items-start justify-between gap-x-2 gap-y-0.5">
            <span class="min-w-0 text-xs font-medium wrap-anywhere text-(--text-primary)">{{
              effect.name
            }}</span>
            <span
              class="rounded px-1.5 py-px text-[10px] font-medium"
              :class="
                effect.retained
                  ? 'bg-(--success)/10 text-(--success)'
                  : 'bg-(--card-bg-soft) text-(--text-muted)'
              "
            >
              {{ t(effect.retained ? 'inspector.effectRetained' : 'inspector.effectOmitted') }}
            </span>
          </div>
          <div class="font-mono text-[11px] leading-4 wrap-anywhere text-(--text-muted)">
            {{ effect.path }}
          </div>
          <template v-if="effect.metadata">
            <div class="mt-0.5 text-[11px] text-(--text-muted)">
              {{ effect.metadata.dtype
              }}<template v-if="effect.metadata.unit"> · {{ effect.metadata.unit }}</template>
            </div>
            <MarkdownDescription
              v-if="effect.metadata.description"
              class="mt-1 text-xs text-(--text-muted)"
              :source="effect.metadata.description"
            />
          </template>
        </li>
      </ul>
    </div>
  </section>
</template>
