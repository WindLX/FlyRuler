<script setup lang="ts">
import { onMounted, ref, watch } from "vue";
import { useData } from "vitepress";

const props = defineProps<{ graph: string }>();

const { isDark } = useData();
const container = ref<HTMLElement | null>(null);
const source = ref("");
const failed = ref(false);

let counter = 0;

function decodeGraph(graph: string): string {
  const bytes = Uint8Array.from(atob(graph), (character) =>
    character.charCodeAt(0),
  );
  return new TextDecoder().decode(bytes);
}

async function draw(): Promise<void> {
  const target = container.value;
  if (target === null) return;
  try {
    const mermaid = (await import("mermaid")).default;
    mermaid.initialize({
      startOnLoad: false,
      securityLevel: "strict",
      theme: isDark.value ? "dark" : "neutral",
    });
    const { svg } = await mermaid.render(
      `flyruler-mermaid-${counter++}`,
      source.value,
    );
    target.innerHTML = svg;
    failed.value = false;
  } catch (error) {
    failed.value = true;
    console.error("[flyruler] Mermaid 渲染失败", error);
  }
}

onMounted(() => {
  source.value = decodeGraph(props.graph);
  void draw();
});

watch(isDark, () => {
  void draw();
});
</script>

<template>
  <div ref="container" class="flyruler-mermaid" />
  <pre v-if="failed" class="flyruler-mermaid-source">{{ source }}</pre>
</template>
