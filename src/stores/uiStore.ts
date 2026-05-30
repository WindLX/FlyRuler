import { defineStore } from "pinia";
import { ref } from "vue";
import type { DialogPayload, ThemeMode, ToastItem } from "@/types";

let toastId = 0;

export const useUiStore = defineStore("ui", () => {
  const theme = ref<ThemeMode>("light");
  const leftPanelOpen = ref(true);
  const rightPanelOpen = ref(true);
  const toasts = ref<ToastItem[]>([]);
  const dialog = ref<{
    open: boolean;
    kind: string;
    payload: DialogPayload | null;
  }>({ open: false, kind: "", payload: null });

  const storedTheme = localStorage.getItem("fr-graph-theme");
  if (storedTheme === "dark" || storedTheme === "light") {
    theme.value = storedTheme;
  } else if (window.matchMedia("(prefers-color-scheme: dark)").matches) {
    theme.value = "dark";
  }

  function setTheme(next: ThemeMode) {
    theme.value = next;
    localStorage.setItem("fr-graph-theme", next);
  }

  function toggleTheme() {
    setTheme(theme.value === "dark" ? "light" : "dark");
  }

  function pushToast(item: Omit<ToastItem, "id">) {
    const id = `toast_${++toastId}`;
    toasts.value.push({ id, ...item });
    setTimeout(() => {
      toasts.value = toasts.value.filter((t) => t.id !== id);
    }, 4000);
  }

  function removeToast(id: string) {
    toasts.value = toasts.value.filter((t) => t.id !== id);
  }

  function openDialog(kind: string, payload: DialogPayload) {
    dialog.value = { open: true, kind, payload };
  }

  function closeDialog() {
    dialog.value = { open: false, kind: "", payload: null };
  }

  return {
    theme,
    leftPanelOpen,
    rightPanelOpen,
    toasts,
    dialog,
    setTheme,
    toggleTheme,
    pushToast,
    removeToast,
    openDialog,
    closeDialog,
  };
});
