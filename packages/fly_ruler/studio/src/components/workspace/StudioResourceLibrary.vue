<script setup lang="ts">
import { computed, ref } from 'vue'
import { useStudioStore } from '@/stores/studioStore'
import type { ResourceKind } from '@/types/studio'
import { useI18n } from 'vue-i18n'
import StudioSourceAdapter from './StudioSourceAdapter.vue'
import { resourceDisplayPath } from '@/utils/resourceLabels'
import { useUiStore } from '@/stores/uiStore'

const studio = useStudioStore()
const ui = useUiStore()
const { t } = useI18n()
const activePlotId = computed(() =>
  studio.documents.some(
    (document) => document.id === studio.sourceDocumentId && document.kind === 'plot',
  )
    ? studio.sourceDocumentId
    : null,
)
const rootPath = ref('')
const selected = ref(new Set<string>())
const filter = ref<ResourceKind | 'all'>('all')
const visible = computed(() =>
  studio.resources.filter((resource) => filter.value === 'all' || resource.kind === filter.value),
)
async function browse(path: string) {
  rootPath.value = path
  await studio.browse(path)
}
function toggle(path: string) {
  const next = new Set(selected.value)
  if (next.has(path)) next.delete(path)
  else next.add(path)
  selected.value = next
}
async function add() {
  await studio.addRoots([...selected.value])
  selected.value = new Set()
}
async function addCurrentDirectory() {
  if (studio.listing?.path) await studio.addRoots([studio.listing.path])
}
async function relocate(rootId: string) {
  const root = studio.roots.find((item) => item.id === rootId)
  if (!root) return
  const path = window.prompt(t('studio.relocateRootPrompt'), root.path)?.trim()
  if (!path || path === root.path) return
  try {
    await studio.relocateRoot(rootId, path)
  } catch (cause) {
    ui.pushToast({ title: cause instanceof Error ? cause.message : String(cause), tone: 'danger' })
  }
}
</script>

<template>
  <section class="studio-library">
    <header>
      <strong>{{ t('studio.resources') }}</strong
      ><button data-testid="add-resources" @click="browse('')">{{ t('studio.addPath') }}</button>
    </header>
    <div class="library-filters">
      <button
        v-for="kind in ['all', 'data', 'script', 'model'] as const"
        :key="kind"
        :class="{ active: filter === kind }"
        @click="filter = kind"
      >
        {{ t(`studio.${kind}`) }}
      </button>
    </div>
    <div v-if="studio.listing" class="directory-browser">
      <div class="path-row">
        <button :aria-label="t('studio.parentDirectory')" @click="browse(studio.listing.parent)">
          ↑</button
        ><input
          v-model="rootPath"
          data-testid="resource-path"
          @keydown.enter="browse(rootPath)"
        /><button @click="browse(rootPath)">{{ t('studio.openDirectory') }}</button>
      </div>
      <div v-if="studio.listing.recent.length" class="recent-paths">
        <small>{{ t('studio.recentPaths') }}</small
        ><button
          v-for="path in studio.listing.recent"
          :key="path"
          :title="path"
          @click="browse(path)"
        >
          {{ path }}
        </button>
      </div>
      <div v-for="entry in studio.listing.entries" :key="entry.path" class="directory-entry">
        <input
          type="checkbox"
          :aria-label="entry.name"
          :checked="selected.has(entry.path)"
          @change="toggle(entry.path)"
        />
        <button @click="entry.kind === 'directory' ? browse(entry.path) : toggle(entry.path)">
          {{ entry.kind === 'directory' ? '▸' : '□' }} {{ entry.name }}
        </button>
      </div>
      <div class="directory-actions">
        <button @click="addCurrentDirectory">{{ t('studio.addCurrentDirectory') }}</button
        ><button v-if="selected.size" class="add-selected" @click="add">
          {{ t('studio.addSelected', { count: selected.size }) }}
        </button>
      </div>
    </div>
    <ul class="resource-list">
      <li v-for="root in studio.roots" :key="root.id">
        <span :title="root.path">{{ root.path }}</span
        ><button
          :aria-label="t('studio.relocateRoot')"
          :title="t('studio.relocateRoot')"
          @click="relocate(root.id)"
        >
          {{ t('studio.relocateRoot') }}</button
        ><button
          :aria-label="t('studio.removeRoot')"
          :title="t('studio.removeRoot')"
          @click="studio.removeRoot(root.id)"
        >
          ×
        </button>
      </li>
      <li v-for="resource in visible" :key="resource.id" :class="{ missing: resource.missing }">
        <button class="resource-open" :title="resource.path" @click="studio.openResource(resource)">
          <small>{{ resource.kind }}</small
          ><span
            ><strong>{{ resource.name }}</strong
            ><small class="resource-location">{{
              resourceDisplayPath(
                studio.roots.find((root) => root.id === resource.rootId),
                resource.relativePath,
              )
            }}</small></span
          >
        </button>
      </li>
    </ul>
    <StudioSourceAdapter v-if="activePlotId" :key="activePlotId" :document-id="activePlotId" />
  </section>
</template>

<style scoped>
.studio-library {
  height: 100%;
  overflow: auto;
  color: var(--text-primary);
  font-size: 12px;
}
.studio-library header,
.library-filters,
.path-row,
.resource-list li {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 6px;
  padding: 9px;
}
.library-filters button,
.studio-library button {
  border: 0;
  background: transparent;
  color: inherit;
  cursor: pointer;
}
.library-filters .active {
  color: var(--accent);
}
.directory-browser {
  padding: 8px;
  border-bottom: 1px solid var(--border);
}
.path-row input {
  min-width: 0;
  flex: 1;
}
.recent-paths {
  display: flex;
  flex-direction: column;
  align-items: stretch;
  gap: 3px;
  padding: 6px 0;
}
.recent-paths button {
  text-align: left;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.directory-entry {
  display: flex;
  width: 100%;
  align-items: center;
  gap: 6px;
  padding: 5px;
  text-align: left;
}
.directory-entry > button {
  flex: 1;
  text-align: left;
}
.directory-actions {
  display: flex;
  justify-content: space-between;
  padding: 7px 0;
}
.add-selected {
  color: var(--accent) !important;
}
.resource-list {
  list-style: none;
  padding: 0;
}
.resource-list li {
  border-bottom: 1px solid var(--border);
}
.resource-list .missing {
  opacity: 0.5;
}
.resource-open {
  display: flex;
  gap: 8px;
  align-items: center;
  text-align: left;
}
.resource-open > span {
  display: flex;
  min-width: 0;
  flex-direction: column;
}
.resource-open small {
  text-transform: uppercase;
  color: var(--text-muted);
}
.resource-open .resource-location {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  text-transform: none;
}
</style>
