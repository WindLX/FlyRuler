import { defineStore } from "pinia";
import { ref } from "vue";

export type ViewMode = "modeling" | "simulation" | "analysis";

export const useUiStore = defineStore("ui", () => {
  const currentView = ref<ViewMode>("modeling");
  const activeTab = ref<string>("Modeling");

  // Modal states
  const showFileModal = ref(false);
  const showCompileModal = ref(false);

  // Sidebar states (Modeling View)
  const showLibrary = ref(true);
  const showModelingConfig = ref(false);

  const setView = (view: ViewMode) => {
    currentView.value = view;
  };

  return {
    currentView,
    activeTab,
    showFileModal,
    showCompileModal,
    showLibrary,
    showModelingConfig,
    setView,
  };
});
