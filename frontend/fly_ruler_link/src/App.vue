<script setup lang="ts">
import TopBar from './components/TopBar.vue';
import StatusBar from './components/StatusBar.vue';
import ModelingView from './views/ModelingView.vue';
import SimulationView from './views/SimulationView.vue';
import AnalysisView from './views/AnalysisView.vue';
import { useUiStore } from './stores/uiStore';

const uiStore = useUiStore();
</script>

<template>
  <div class="flex flex-col h-screen w-screen overflow-hidden bg-slate-100">
    <!-- Top Navigation (Ribbon) -->
    <TopBar />

    <!-- Main Content Area -->
    <div class="flex-1 overflow-hidden relative">
      <KeepAlive>
        <component :is="uiStore.currentView === 'modeling' ? ModelingView :
          uiStore.currentView === 'simulation' ? SimulationView :
            AnalysisView" />
      </KeepAlive>

      <!-- Modals (Placeholder) -->
      <div v-if="uiStore.showFileModal" class="absolute inset-0 bg-black/50 flex items-center justify-center z-50">
        <div class="bg-white p-6 rounded shadow-lg w-96">
          <h3 class="text-lg font-bold mb-4">File Operations</h3>
          <p class="text-slate-600 mb-4">Load / Save model dialog would go here.</p>
          <button @click="uiStore.showFileModal = false" class="px-4 py-2 bg-blue-600 text-white rounded">Close</button>
        </div>
      </div>

      <div v-if="uiStore.showCompileModal" class="absolute inset-0 bg-black/50 flex items-center justify-center z-50">
        <div class="bg-white p-6 rounded shadow-lg w-96">
          <h3 class="text-lg font-bold mb-4">Compilation</h3>
          <p class="text-slate-600 mb-4">Compiler settings and build progress would go here.</p>
          <button @click="uiStore.showCompileModal = false"
            class="px-4 py-2 bg-blue-600 text-white rounded">Close</button>
        </div>
      </div>
    </div>

    <!-- Bottom Status Bar -->
    <StatusBar />
  </div>
</template>