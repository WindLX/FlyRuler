<script setup lang="ts">
// 模块职责：统一展示 Block、System 和 Port 的 Markdown/KaTeX 描述。渲染是纯计算，
// 长段落换行；代码块、表格和块公式在自己的区域横向滚动，保留窄面板的可读性。
import { computed, shallowRef, useId, useTemplateRef, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { renderDescription } from '@/utils/description'
import 'katex/dist/katex.min.css'

const COLLAPSED_HEIGHT = 144
const props = defineProps<{ source: string }>()
const { t } = useI18n()
const content = useTemplateRef<HTMLDivElement>('content')
const contentId = useId()
const expanded = shallowRef(false)
const overflowing = shallowRef(false)
const html = computed(() => renderDescription(props.source))

watch(
  () => props.source,
  () => {
    expanded.value = false
  },
  { flush: 'sync' },
)

// 观察实际内容高度和宽度，文字、公式字体及侧栏宽度变化后都能重新判断是否需要展开。
watch(
  content,
  (element, _previous, onCleanup) => {
    overflowing.value = false
    if (!element) return
    const measure = () => {
      overflowing.value = element.scrollHeight > COLLAPSED_HEIGHT + 1
    }
    const observer = new ResizeObserver(measure)
    observer.observe(element)
    onCleanup(() => observer.disconnect())
    measure()
  },
  { flush: 'post' },
)
</script>

<template>
  <div v-if="html" class="description-markdown">
    <!-- 原文不能直接进入 v-html；renderDescription 禁用 HTML 输入并限制数学命令。 -->
    <!-- eslint-disable vue/no-v-html -->
    <div
      :id="contentId"
      ref="content"
      class="description-content"
      :class="{
        'description-content-collapsed': !expanded,
        'description-content-faded': overflowing && !expanded,
      }"
      :style="{ '--description-height': `${COLLAPSED_HEIGHT}px` }"
      v-html="html"
    />
    <!-- eslint-enable vue/no-v-html -->
    <button
      v-if="overflowing"
      type="button"
      class="description-toggle"
      :aria-expanded="expanded"
      :aria-controls="contentId"
      @click="expanded = !expanded"
    >
      {{ expanded ? t('description.collapse') : t('description.expand') }}
    </button>
  </div>
</template>

<style scoped>
.description-markdown {
  min-width: 0;
  max-width: 100%;
  overflow-wrap: anywhere;
  line-height: 1.6;
}

.description-content-collapsed {
  max-height: var(--description-height);
  overflow: clip;
}

.description-content-faded {
  mask-image: linear-gradient(#000 calc(100% - 24px), transparent);
}

.description-toggle {
  margin-top: 0.4em;
  border-radius: 3px;
  color: var(--accent);
  font-size: inherit;
  cursor: pointer;
}

.description-toggle:hover {
  text-decoration: underline;
}

.description-toggle:focus-visible {
  outline: 2px solid var(--accent);
  outline-offset: 2px;
}

.description-markdown :deep(p),
.description-markdown :deep(ul),
.description-markdown :deep(ol),
.description-markdown :deep(blockquote),
.description-markdown :deep(pre),
.description-markdown :deep(.description-table) {
  margin: 0.6em 0;
}

.description-content :deep(> :first-child) {
  margin-top: 0;
}

.description-content :deep(> :last-child) {
  margin-bottom: 0;
}

.description-markdown :deep(h1),
.description-markdown :deep(h2),
.description-markdown :deep(h3),
.description-markdown :deep(h4),
.description-markdown :deep(h5),
.description-markdown :deep(h6) {
  margin: 0.9em 0 0.4em;
  font-size: 1.1em;
  font-weight: 600;
  color: var(--text-primary);
}

.description-markdown :deep(ul) {
  padding-left: 1.5em;
  list-style: disc;
}

.description-markdown :deep(ol) {
  padding-left: 1.5em;
  list-style: decimal;
}

.description-markdown :deep(li + li) {
  margin-top: 0.25em;
}

.description-markdown :deep(a) {
  color: var(--accent);
  text-decoration: underline;
  text-underline-offset: 2px;
}

.description-markdown :deep(blockquote) {
  border-left: 2px solid var(--border-strong);
  padding-left: 0.8em;
  color: var(--text-muted);
}

.description-markdown :deep(code) {
  border-radius: 3px;
  padding: 0.1em 0.3em;
  background: var(--card-bg-soft);
  font-size: 0.95em;
}

.description-markdown :deep(pre),
.description-markdown :deep(.description-table),
.description-markdown :deep(.katex-display) {
  max-width: 100%;
  overflow-x: auto;
  overflow-y: hidden;
}

.description-markdown :deep(pre) {
  border: 1px solid var(--border-color);
  border-radius: 4px;
  padding: 0.6em;
  white-space: pre;
  overflow-wrap: normal;
}

.description-markdown :deep(pre code) {
  padding: 0;
  background: transparent;
}

.description-markdown :deep(table) {
  width: max-content;
  border-collapse: collapse;
  min-width: 100%;
}

.description-markdown :deep(th),
.description-markdown :deep(td) {
  min-width: 6em;
  max-width: 24em;
  border: 1px solid var(--border-color);
  padding: 0.3em 0.6em;
  text-align: left;
}

.description-markdown :deep(th) {
  background: var(--card-bg-soft);
  font-weight: 600;
}

.description-markdown :deep(img) {
  max-width: 100%;
}

.description-markdown :deep(.katex) {
  display: inline-block;
  max-width: 100%;
  padding: 0.15em 0;
  overflow-x: auto;
  overflow-y: hidden;
  font-size: 1.1em;
  vertical-align: middle;
}

.description-markdown :deep(.katex-display > .katex) {
  display: block;
  max-width: none;
  padding: 0;
  overflow: visible;
}

.description-markdown :deep(.katex-display) {
  margin: 0.7em 0;
  padding: 0.2em 0;
}

.description-markdown :deep(.katex-error) {
  color: var(--danger) !important;
  white-space: pre-wrap;
  overflow-wrap: anywhere;
}
</style>
