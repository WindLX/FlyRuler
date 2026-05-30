<script setup lang="ts">
import { computed, nextTick, watch } from "vue";
import { VueFlow, useVueFlow } from "@vue-flow/core";
import { Background } from "@vue-flow/background";
import { Controls } from "@vue-flow/controls";
import { MiniMap } from "@vue-flow/minimap";
import { useSystemStore } from "@/stores/systemStore";
import { autoLayout } from "@/composables/useAutoLayout";
import BlockNode from "./BlockNode.vue";
import SubsystemNode from "./SubsystemNode.vue";
import ExposedPortNode from "./ExposedPortNode.vue";

const systemStore = useSystemStore();

const rawNodes = computed(() => systemStore.currentNodes);
const rawEdges = computed(() => systemStore.currentEdges);

const nodes = computed(() => autoLayout(rawNodes.value, rawEdges.value));
const edges = computed(() => rawEdges.value);

const { fitView } = useVueFlow();

watch([() => nodes.value.length, () => edges.value.length], async () => {
  await nextTick();
  fitView({ padding: 0.2, duration: 300 });
});

// eslint-disable-next-line @typescript-eslint/no-explicit-any
function onNodeClick({ node }: any) {
  systemStore.selectNode(node.id);
}

// eslint-disable-next-line @typescript-eslint/no-explicit-any
function onNodeDoubleClick({ node }: any) {
  if (node.type === "subsystem") {
    systemStore.enterSubsystem(node.id);
  }
}

function onPaneClick() {
  systemStore.selectNode(null);
}
</script>

<template>
  <div
    class="relative h-full w-full rounded-md border border-(--border-color) overflow-hidden"
  >
    <VueFlow
      :nodes="nodes"
      :edges="edges"
      :fit-view-on-init="true"
      :nodes-connectable="false"
      :snap-to-grid="true"
      :snap-grid="[10, 10]"
      @node-click="onNodeClick"
      @node-double-click="onNodeDoubleClick"
      @pane-click="onPaneClick"
    >
      <Background pattern-color="var(--border-color)" :gap="20" />
      <Controls />
      <MiniMap
        mask-color="rgba(15, 23, 42, 0.1)"
        node-color="var(--accent)"
        :node-border-radius="4"
      />

      <template #node-block="nodeProps">
        <BlockNode :data="nodeProps.data" :selected="nodeProps.selected" />
      </template>
      <template #node-subsystem="nodeProps">
        <SubsystemNode
          :data="nodeProps.data"
          :selected="nodeProps.selected"
          @enter="systemStore.enterSubsystem(nodeProps.id)"
        />
      </template>
      <template #node-exposedInput="nodeProps">
        <ExposedPortNode
          :data="nodeProps.data"
          :selected="nodeProps.selected"
          type="exposedInput"
        />
      </template>
      <template #node-exposedOutput="nodeProps">
        <ExposedPortNode
          :data="nodeProps.data"
          :selected="nodeProps.selected"
          type="exposedOutput"
        />
      </template>
    </VueFlow>

    <!-- Loading overlay -->
    <div
      v-if="systemStore.loading"
      class="absolute inset-0 flex items-center justify-center bg-(--shell-bg)/80 z-10"
    >
      <div class="text-sm text-(--text-muted)">Loading system...</div>
    </div>

    <!-- Error overlay -->
    <div
      v-else-if="systemStore.error"
      class="absolute inset-0 flex items-center justify-center bg-(--shell-bg)/80"
    >
      <div class="text-sm text-(--danger)">{{ systemStore.error }}</div>
    </div>

    <!-- Empty state -->
    <div
      v-else-if="!systemStore.system"
      class="absolute inset-0 flex flex-col items-center justify-center gap-2 z-10"
    >
      <div class="text-sm font-medium text-(--text-muted)">No system data</div>
      <div class="text-xs text-(--text-disabled)">
        Place a System JSON file in the data directory
      </div>
    </div>
  </div>
</template>
